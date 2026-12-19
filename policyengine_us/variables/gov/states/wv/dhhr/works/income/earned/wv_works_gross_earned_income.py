from policyengine_us.model_api import *


class wv_works_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Gross earned income counted by West Virginia WORKS"
    unit = USD
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=583"
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        age_limit = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        under_18 = person("monthly_age", period) < age_limit
        enrolled = person("is_in_secondary_school", period.this_year)
        gross_earned = person("tanf_gross_earned_income", period)
        return where(under_18 & enrolled, 0, gross_earned)
