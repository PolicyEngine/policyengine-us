from policyengine_us.model_api import *


class ga_tanf_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Georgia TANF age requirement for a child"
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1305/"
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("monthly_age", period)
        student = person("is_in_secondary_school", period.this_year)
        return age < where(student, p.student, p.non_student)
