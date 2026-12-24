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
        # Use tax unit roles to identify children living with a caretaker.
        return (age < age_limit) & ~person("is_tax_unit_head_or_spouse", year)
