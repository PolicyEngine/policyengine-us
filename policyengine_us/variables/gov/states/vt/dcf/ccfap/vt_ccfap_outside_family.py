from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def _spouse_rows(person, year, row):
    """Return spouse rows and age-only flags independently for each home."""
    couples = couples_by_household(person.simulation)
    if couples is not None:
        # Charts repeat each household's people in the same order.
        partners, guessed = couples
        place = row % len(partners)
        spouse = partners[place]
        return where(spouse >= 0, row - place + spouse, -1), guessed[place]

    couple = person.marital_unit
    spouse = where(couple.nb_persons() == 2, couple.sum(row) - row, -1)
    return spouse.astype(int), couple("is_couple_inferred_from_ages", year)


class vt_ccfap_outside_family(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Person outside the Vermont CCFAP family"
    reference = (
        # PDF pages 4-5, 10
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=4",
        # PDF pages 3-4
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=3",
    )

    def formula_2009_02_09(person, period, parameters):
        year = period.this_year
        minor = person("age_in_month", period) < 18
        child = minor | person("vt_ccfap_child_before_assets", period)
        status = person("vt_ccfap_primary_caretaker_status", period)
        reported = status == status.possible_values.PRIMARY_CARETAKER
        excluded = status == status.possible_values.NOT_PRIMARY_CARETAKER
        dependent = person("is_tax_unit_dependent", year)
        minor_caretaker = minor & person("vt_ccfap_is_primary_caretaker", period)

        # A parent living elsewhere still fills a parent slot. A blank or
        # repeated ID leaves room for another adult to be the other parent.
        parent_1 = person("parent_1_id", year)
        parent_2 = person("parent_2_id", year)
        both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        first = where(unit[first] == unit, first, -1)
        second = where(unit[second] == unit, second, -1)
        sole_parent = (first >= 0) ^ (second >= 0)
        parent = np.maximum(first, second)
        attends = person("vt_ccfap_has_care_schedule", period) | (
            person("vt_ccfap_child_bill", period) > 0
        )
        in_care = child & attends

        # Each child must rule this adult out. With just one resident
        # parent, follow that parent's own links to identify grandparents.
        row = np.arange(person.count)
        named_parent = person.filled_array(False)
        care_parent = person.filled_array(False)
        names_all = person.filled_array(True)
        needs_spouse_check = person.filled_array(False)
        spouse_row, guessed = _spouse_rows(person, year, row)
        has_spouse = spouse_row >= 0
        shown = person.spm_unit.any(child)
        for other in group_member_indices(person.spm_unit):
            is_child = (other >= 0) & child[other]
            names = (first[other] == row) | (second[other] == row)
            named_parent |= is_child & names
            cares = (other >= 0) & in_care[other]
            care_parent |= cares & names
            names_all &= ~cares | names
            named = parent[other]
            grandparent = sole_parent[other] & ~child[named]
            grandparent &= (first[named] == row) | (second[named] == row)
            needs_spouse_check |= is_child & ~grandparent
            # Age alone can pair a grandparent with an unnamed parent.
            # Keep both unless the child names the other adult as a parent.
            linked = is_child & grandparent
            spouse_linked = has_spouse & linked[spouse_row]
            unclear = guessed & (linked != spouse_linked)
            unclear &= (row != named) & (spouse_row != named)
            grandparent = ~unclear & (linked | spouse_linked)
            shown &= ~is_child | grandparent | both_named[other]

        kept = named_parent | reported
        spouse = kept | (has_spouse & kept[spouse_row])
        shown &= ~(needs_spouse_check & spouse)

        # CDD.1110 A.1.a and A.1.c. A reported noncaretaker must be
        # named by every child in care or share a child with a parent
        # of a child in care who is not reported as a noncaretaker.
        in_common = person.filled_array(False)
        for other in group_member_indices(person.spm_unit):
            both_here = (first[other] >= 0) & (second[other] >= 0)
            names = (first[other] == row) | (second[other] == row)
            partner = where(both_here & names, first[other] + second[other] - row, row)
            in_common |= (
                (other >= 0)
                & child[other]
                & both_here
                & names
                & care_parent[partner]
                & ~excluded[partner]
            )
        own = named_parent & (names_all | in_common)
        # A.1.a.ii includes a resident spouse. Age alone cannot confirm a marriage.
        anchor = reported | (care_parent & ~excluded) | own
        stays = own | (has_spouse & ~guessed & anchor[spouse_row])
        # A minor caretaker may apply through a guardian.
        by_ids = shown & ~named_parent & ~person.spm_unit.any(minor_caretaker)
        outside = ~child & ~reported & ~dependent & ((excluded & ~stays) | by_ids)

        # CDD.1110 A.1.c combines unmarried parents with a child in
        # common. Separate families only when every child names both
        # parents and exactly one lives here, with no spouse or guardian.
        unit_members = person.spm_unit
        uncertain = (child & ~(both_named & sole_parent)) | reported
        uncertain |= named_parent & (has_spouse | child | dependent)
        separate = (unit_members.sum(named_parent) > 1) & ~unit_members.any(uncertain)
        if np.any(separate):
            # A sibling at home still belongs to the parent seeking care.
            # If multiple families use care, no single share identifies them.
            applicant = person.filled_array(False)
            applicant[parent[separate & in_care]] = True
            one_family = separate & (unit_members.sum(applicant) == 1)
            outside |= one_family & (
                (named_parent & ~applicant) | (child & ~applicant[parent])
            )
        return outside & person.spm_unit.any(~child & ~outside)
