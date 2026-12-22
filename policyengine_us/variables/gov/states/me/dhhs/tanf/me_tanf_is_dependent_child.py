from policyengine_us.model_api import *


class me_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Maine TANF dependent child"
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. II, Section A(2)
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=2"
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        p = parameters(period).gov
        limit = p.states.me.dhhs.tanf.dependent_child_age_limit
        year = period.this_year
        age = person("age", year)
        # is_full_time_student is false by default from age 18. The federal
        # age test in is_person_demographic_tanf_eligible counts anyone under
        # 19 in secondary school as a child without it, so this does too.
        full_time = person("is_full_time_student", year) | (
            age < p.hhs.tanf.cash.eligibility.age_limit.student
        )
        student = person("is_in_secondary_school", year) & full_time
        return age < where(student, limit.student, limit.non_student)
