from policyengine_us.model_api import *


class me_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Maine TANF dependent child"
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. II, Section A(2)
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=2"
    defined_for = StateCode.ME

    def formula_1997_06_12(person, period, parameters):
        limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        age = person("age_in_month", period)
        # The chart treats a secondary pupil as full time unless part-time
        # attendance is reported. A stored false for is_full_time_student
        # is also the default for a blank answer from age 18.
        student = person("is_in_secondary_school", period.this_year) & ~person(
            "me_tanf_part_time_secondary_student", period
        )
        return age < where(student, limit.student, limit.non_student)
