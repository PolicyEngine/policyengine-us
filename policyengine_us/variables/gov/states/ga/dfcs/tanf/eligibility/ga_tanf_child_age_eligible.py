from policyengine_us.model_api import *


class ga_tanf_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Georgia TANF age requirement for a child"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1305/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1347/",
        # PDF pages 26,56
        "https://dfcs.georgia.gov/document/document/georgias-tanf-state-plan-renewal-fy2026pdf/download#page=26",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("monthly_age", period)
        # Section 1347 includes college. Assume satisfactory attendance
        # and that the family elects to include an eligible student.
        full_time = person("is_full_time_student", period.this_year)
        return age < where(full_time, p.student, p.non_student)
