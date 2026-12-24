from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.eligibility.ia_fip_reported_caretaker_role import (
    IAFIPCaretakerRole,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


def lives_with_another(person, selected):
    """Whether someone else in both the tax unit and the SPM unit is selected."""
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    spm_unit = person.spm_unit.reference_entity
    pair = tax_unit.astype(np.int64) * spm_unit.count + spm_unit.members_entity_id
    _, family = np.unique(pair, return_inverse=True)
    return np.bincount(family, weights=selected)[family] > selected


class ia_fip_caretaker_role(Variable):
    value_type = Enum
    entity = Person
    possible_values = IAFIPCaretakerRole
    default_value = IAFIPCaretakerRole.NONE
    label = "Iowa FIP caretaker's relationship and participation"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31",
        "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1",
    )
    documentation = (
        "Uses ia_fip_reported_caretaker_role when supplied. Otherwise a "
        "co-resident whom an eligible child's parent ids name is a parent, "
        "that parent's spouse whom no eligible child's ids name is a "
        "stepparent, and the head of a tax unit and the head's spouse are "
        "presumed to be the parents of another eligible person in it who has "
        "no parent ids, even when they are minors themselves."
    )

    def formula(person, period, parameters):
        year = period.this_year
        # A caretaker needs a child of their own who can qualify the family.
        child = person("ia_fip_is_child", period) & person(
            "ia_fip_immigration_status_eligible_person", period
        )
        unit_id = person.spm_unit.reference_entity.members_entity_id
        parents = np.concatenate(
            [
                parent[child & (parent >= 0) & (unit_id[parent] == unit_id)]
                for parent in co_resident_parent_indices(person, year)
            ]
        )
        linked_parent = np.bincount(parents, minlength=person.count) > 0

        # The child must share both the tax unit and the SPM unit. A minor who
        # heads the unit, or is married to its head, can be the child's parent.
        # A tax unit of minors has no head, so its oldest member stands in.
        unlinked_child = child & ~has_parent_ids(person, year)
        filer = person("is_tax_unit_head_or_spouse", year)
        oldest = person.get_rank(person.tax_unit, -person("age", year)) == 0
        head = filer | (oldest & ~person.tax_unit.any(filer))
        presumed_parent = (
            person.marital_unit.any(head)
            & (~has_parent_ids(person, year) | person("is_parent", year))
            & lives_with_another(person, unlinked_child)
        )
        # A stepparent lives in the same SPM unit as the parent they are married to.
        spouse_unit = person.marital_unit.max(where(linked_parent, unit_id, -1))
        stepparent = (spouse_unit == unit_id) | (
            filer & lives_with_another(person, linked_parent & filer)
        )
        reported = person("ia_fip_reported_caretaker_role", period)
        r = IAFIPCaretakerRole
        derived = select(
            [linked_parent | presumed_parent, stepparent],
            [r.PARENT, r.STEPPARENT],
            default=r.NONE,
        )
        return where(reported == r.NOT_REPORTED, derived, reported.decode())
