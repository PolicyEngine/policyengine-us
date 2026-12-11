from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def eceap_parent_or_guardian_links(person, period, applicants):
    """Yield household-member indices and their match to each applicant."""
    unit = person.spm_unit.reference_entity.members_entity_id
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", period)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    first, second = co_resident_parent_indices(person, period)
    first_missing = person("parent_1_id", period) == 0
    second_missing = person("parent_2_id", period) == 0
    missing_slots = first_missing.astype(int) + second_missing

    # Account for linked children of any age and for unlinked dependents who
    # could be the filer's children, including younger adult dependents.
    linked = np.concatenate((first, second))
    linked_children = np.bincount(linked[linked >= 0], minlength=person.count)
    unlinked_dependent = ~has_parent_ids(person, period) & person(
        "is_tax_unit_dependent", period
    )
    other_child_dependents = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        is_own_parent = (member == first) | (member == second)
        other_child_dependents += (
            (member >= 0)
            & (tax_unit[member] == tax_unit)
            & unlinked_dependent[member]
            & (age[member] < age)
            & ~is_own_parent
        )
    available_children = (
        person("own_children_in_household", period)
        - linked_children
        - where(head_or_spouse, other_child_dependents, 0)
    )
    is_parent = person("is_parent", period)
    rows = np.arange(person.count)

    # A supplied mask identifies the guardians of a sole applicant. It cannot
    # identify which of several children a flagged person cares for.
    if has_input_for_period(
        person.simulation, "wa_eceap_is_parent_or_guardian", period
    ):
        reported = person("wa_eceap_is_parent_or_guardian", period)
        use_reported = (person.spm_unit.sum(applicants) == 1) & person.spm_unit.any(
            reported
        )
    else:
        reported = use_reported = np.zeros(person.count, dtype=bool)

    def candidates():
        for member in household_member_indices(person):
            in_family = applicants & (member >= 0) & (unit[member] == unit)
            identified = (member == first) | (member == second)
            can_infer = (
                in_family & ~identified & ~applicants[member] & (missing_slots > 0)
            )
            same_tax_unit = tax_unit[member] == tax_unit
            claimant = can_infer & same_tax_unit & head_or_spouse[member]
            # Restore the applicant's own count when testing their claimant.
            claimed_applicant = (
                claimant
                & unlinked_dependent
                & (age < age[member])
                & (rows != first[member])
                & (rows != second[member])
            )
            evidence = is_parent[member] & (
                available_children[member] + claimed_applicant > 0
            )
            yield (
                member,
                in_family,
                identified,
                (
                    claimant & evidence,
                    can_infer & ~same_tax_unit & evidence,
                    claimant & ~evidence,
                ),
            )

    # Fill only unknown slots. Prefer resident-child evidence and leave a slot
    # unresolved when equally supported candidates outnumber the open slots.
    counts = np.zeros((3, person.count), dtype=int)
    for _, _, _, tiers in candidates():
        for count, tier in zip(counts, tiers):
            count += tier
    permitted = []
    remaining_slots = missing_slots
    for count in counts:
        permitted.append(count <= remaining_slots)
        remaining_slots = max_(remaining_slots - count, 0)

    for member, in_family, identified, tiers in candidates():
        inferred = np.logical_or.reduce(
            [tier & has_room for tier, has_room in zip(tiers, permitted)]
        )
        yield (
            member,
            in_family & where(use_reported, reported[member], identified | inferred),
        )


class wa_eceap_is_parent_or_guardian(Variable):
    value_type = bool
    entity = Person
    label = "Parent or guardian of a Washington ECEAP applicant"
    definition_period = YEAR
    defined_for = StateCode.WA
    documentation = (
        "Whether this person is a co-resident parent or guardian of any ECEAP "
        "applicant in the modeled SPM family. For a family with one applicant, "
        "identify all parents and guardians directly where relationships are "
        "ambiguous. With several applicants, use each child's parent IDs. "
        "Each unknown parent slot can use resident-child evidence and the "
        "applicant's tax-unit head or spouse as a fallback."
    )
    reference = (
        # PDF pages 48-49
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        # PDF pages 5, 8
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=5",
    )

    def formula(person, period, parameters):
        applicants = person("age", period) < 6
        parents = np.zeros(person.count, dtype=bool)
        for member, matched in eceap_parent_or_guardian_links(
            person, period, applicants
        ):
            parents[member[matched]] = True
        return parents
