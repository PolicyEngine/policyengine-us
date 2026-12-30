from policyengine_us.model_api import *


class nh_fanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "New Hampshire FANF dependent child"
    definition_period = MONTH
    reference = "https://gc.nh.gov/rsa/html/xii/167/167-78.htm"
    defined_for = StateCode.NH

    def formula(person, period, parameters):
        # Current RSA 167:78 VI. Earlier years were not checked.
        p = parameters(period).gov.states.nh.dhhs.fanf.dependent_child
        year = period.this_year
        age = person("age_in_month", period)
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        age_limit = where(
            full_time_secondary, p.secondary_student_age_limit, p.non_student_age_limit
        )
        from policyengine_us.variables.household.demographic.person._parent_links import (
            linked_child_count,
        )

        parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        married = person.marital_unit.nb_persons() == 2
        # A 12-year gap approximates living with a specified relative.
        annual_age = person("age", year)
        older_relative = person.spm_unit.max(annual_age) >= annual_age + 12
        return (age < age_limit) & ~parent & ~married & older_relative
