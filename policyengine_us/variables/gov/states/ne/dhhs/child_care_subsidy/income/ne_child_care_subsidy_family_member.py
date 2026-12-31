from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def minor_parent_family(person, period, p):
    """Return membership and covered bills for identifiable separate families."""
    year = period.this_year
    spm_unit = person.spm_unit.reference_entity
    first, second = co_resident_parent_indices(person, year)
    unit = spm_unit.members_entity_id
    first_local = (first >= 0) & (unit[first] == unit)
    second_local = (second >= 0) & (unit[second] == unit)

    # A minor parent in a three-generation family lives with both their
    # own parent and their child. The links identify these relationships.
    minor_with_parent = (person("age_in_month", period) < p.adult_age) & (
        first_local | second_local
    )
    through_first = first_local & minor_with_parent[first]
    through_second = second_local & minor_with_parent[second]
    parent_rows = np.concatenate((first[through_first], second[through_second]))
    minor_parent = np.bincount(parent_rows, minlength=person.count) > 0
    minor_parents = spm_unit.sum(minor_parent)
    common_child = spm_unit.any(through_first & through_second)
    separate_family = (minor_parents == 1) | ((minor_parents == 2) & common_child)
    if not np.any(separate_family):
        return None

    # Both parents of each child belong, even if only one is a minor
    # living with their own parent (392 NAC 2-006).
    children = through_first | through_second
    parents = np.concatenate(
        (first[children & first_local], second[children & second_local])
    )
    family_parents = np.bincount(parents, minlength=person.count) > 0
    # A minor parent's spouse need not be listed as the child's parent.
    # Exclude age-inferred couples and parent-child pairs.
    own = np.arange(person.count)
    couple = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
        "is_couple_inferred_from_ages", year
    )
    other = np.where(couple, person.marital_unit.sum(own) - own, own).astype(int)
    spouse = couple & minor_parent[other] & (unit == unit[other])
    for parent in (first, second):
        spouse &= (parent != other) & (parent[other] != own)
    family_parents |= spouse

    # Include the parents' other children under 392 NAC 2-006.01.
    other_child = (person("age_in_month", period) < p.adult_age) & (
        (first_local & family_parents[first]) | (second_local & family_parents[second])
    )
    family = children | family_parents | other_child
    # One award covers all payable bills in this unit. Keep a common
    # income test and fee if a child outside this family also has a bill.
    charge = person("ne_child_care_subsidy_covered_charge", period)
    outside_bill = spm_unit.any(~family & (charge > 0))
    inside_bill = spm_unit.any(family & (charge > 0))
    return family, separate_family, inside_bill, outside_bill


class ne_child_care_subsidy_family_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Member of the Nebraska Child Care Subsidy applicant family"
    defined_for = StateCode.NE
    reference = (
        # PDF pages 10-11
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=10",
        "https://dhhs.ne.gov/Documents/Title-392-Complete.pdf#page=8",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        if not p.count_unborn_children:
            return person.filled_array(True)

        details = minor_parent_family(person, period, p)
        if details is None:
            return person.filled_array(True)
        family, separate_family, _, outside_bill = details
        spm_unit = person.spm_unit.reference_entity
        return family | spm_unit.project(~separate_family | outside_bill)
