from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    identified_parent,
)


def family_size(spm_unit, year):
    excluded = ~spm_unit.members("mn_ccap_family_member", year)
    return spm_unit("spm_unit_size", year) - spm_unit.sum(excluded)


class mn_ccap_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Minnesota CCAP family"
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142E.01#stat.142E.01.14"

    def formula(person, period, parameters):
        first, second = co_resident_parent_indices(person, period)
        units = person.spm_unit.reference_entity.members_entity_id
        linked = ((first >= 0) & (units[first] == units)) | (
            (second >= 0) & (units[second] == units)
        )
        # A parent in a three-generation home can also have a parent here.
        grown_child = linked & (person("age", period) >= 18)
        grown_child &= ~identified_parent(person, period)
        if not grown_child.any():
            return ~grown_child

        # Subdivision 14 keeps supported full-time students. Preserve the
        # existing membership when the student's support is unknown.
        student = where(
            reported(person, "is_full_time_student", period),
            person("is_full_time_student", period),
            person("is_full_time_college_student", period)
            | person("is_in_secondary_school", period)
            | person("is_in_k12_school", period),
        )
        support = "parent_provides_over_half_of_support"
        supported = ~reported(person, support, period) | person(support, period)
        return ~grown_child | (student & supported)
