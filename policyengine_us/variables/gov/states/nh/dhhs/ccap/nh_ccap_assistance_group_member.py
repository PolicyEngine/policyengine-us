from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_student_earnings_unsettled import (
    _entered_or,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def assistance_group_member(person, year):
    # Beside one person's entry Core stores true for everybody else. Only
    # people with an entry of their own leave the rule below.
    name = "nh_ccap_assistance_group_member"
    member = person(name, year)
    if year.start.year < 2024 or not has_input_for_period(
        person.simulation, name, year
    ):
        return member
    return _entered_or(person, name, year, belongs_to_family(person, year))


def assistance_group_size(spm_unit, year):
    # A supplied size can include people without individual records. Beside
    # one unit's entry Core stores zero for the units without one.
    size = spm_unit("spm_unit_size", year)
    size = where(size > 0, size, spm_unit.nb_persons())
    return size - spm_unit.sum(~assistance_group_member(spm_unit.members, year))


def belongs_to_family(person, period):
    # He-C 6910.07(j). An unmarried partner can be a co-parent.
    # Keep the whole unit unless every minor names two distinct
    # parents and lives with at least one of them.
    partner = person("is_unmarried_partner_of_household_head", period)
    adult = _entered_or(person, "is_adult", period, person("age", period) >= 18)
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
    # Without person_id inputs, row numbers can match a child's parent IDs.
    identified = has_input_for_period(person.simulation, "person_id", period) & (
        person("person_id", period) != 0
    )
    return ~(partner & adult & identified & resolved & ~linked & ~parent)


class nh_ccap_assistance_group_member(Variable):
    value_type = bool
    default_value = True
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NH
    label = "Member of the New Hampshire child care scholarship assistance group"
    documentation = (
        "Leave this out if parent IDs show the family. Enter true for a parent's "
        "partner or another adult who is the child's legal guardian or caretaker "
        "relative. An adult filing as head or spouse without a parent or child "
        "link in the home then needs work or another qualifying activity. Enter "
        "false for someone outside the family."
    )
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula_2024(person, period, parameters):
        return belongs_to_family(person, period)
