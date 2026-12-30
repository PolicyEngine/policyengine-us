from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class oh_owf_in_assistance_group(Variable):
    value_type = bool
    default_value = True
    entity = Person
    definition_period = MONTH
    label = "Member of the Ohio Works First assistance group"
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-10",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-40",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20.1",
        "https://codes.ohio.gov/ohio-revised-code/section-5107.02",
    )

    def formula_2016_10_01(person, period, parameters):
        return ~(person("receives_ssi", period) | (person("ssi", period) > 0))

    def formula_2021_04_01(person, period, parameters):
        member = ~(person("receives_ssi", period) | (person("ssi", period) > 0))
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        units = person.spm_unit.reference_entity.members_entity_id
        lives_with_parent = ((first >= 0) & (units[first] == units)) | (
            (second >= 0) & (units[second] == units)
        )
        age = person("age", year)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        minor = age < where(
            person("is_in_secondary_school", period), p.student, p.non_student
        )
        # An unlinked minor might be the adult child's own child.
        unknown_parent = person.spm_unit.any(minor & ~has_parent_ids(person, year))
        parent = is_parent_of_child_in_spm_unit(person, year, minor)
        # An absent parent's ID leaves room for a co-resident parent
        # whose own child count exceeds the links to them.
        unresolved = person.spm_unit.any(minor & (first < 0) & (second < 0))
        extra_child = person("own_children_in_household", year) > linked_child_count(
            person, year
        )
        parent |= unresolved & extra_child
        adult_child = (
            lives_with_parent
            & (age >= p.student)
            & ~unknown_parent
            & ~parent
            & ~person("is_pregnant", period)
        )
        return member & ~adult_child
