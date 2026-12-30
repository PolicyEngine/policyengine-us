from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def assistance_group_size(spm_unit, year):
    # A supplied size can include people without individual records.
    member = spm_unit.members("nh_ccap_assistance_group_member", year)
    return spm_unit("spm_unit_size", year) - spm_unit.sum(~member)


class nh_ccap_assistance_group_member(Variable):
    value_type = bool
    default_value = True
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NH
    label = "Member of the New Hampshire child care scholarship assistance group"
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula_2024(person, period, parameters):
        # He-C 6910.07(j). An unmarried partner can be a co-parent.
        # Keep the whole unit unless every minor names two distinct
        # parents and lives with at least one of them.
        partner = person("is_unmarried_partner_of_household_head", period)
        adult = person("is_adult", period)
        first, second = co_resident_parent_indices(person, period)
        one = person("parent_1_id", period)
        two = person("parent_2_id", period)
        linked = (first >= 0) | (second >= 0)
        unit = person.spm_unit
        group = unit.reference_entity.members_entity_id
        resident = ((first >= 0) & (group[first] == group)) | (
            (second >= 0) & (group[second] == group)
        )
        known = (one != 0) & (two != 0) & (one != two) & resident
        resolved = unit.any(~adult) & ~unit.any(~adult & ~known)
        # A grown child stays in the group. A child of either age
        # can establish the partner's relationship to the family.
        parent = (linked_child_count(person, period) > 0) | person("is_parent", period)
        identified = person("person_id", period) != 0
        return ~(partner & adult & identified & resolved & ~linked & ~parent)
