from policyengine_us.model_api import *


class va_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Virginia UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "va_ui_monetarily_eligible"
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-603/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-226/",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.va.vec.unemployment_insurance.partial
        weekly_amount = person("va_ui_weekly_benefit_amount", period)
        earnings = person("va_ui_gross_weekly_earnings", period).astype(np.float64)
        excess = max_(np.round(earnings, 2) - p.disregard, 0)
        # Candidate: us-va:ui-partial-earnings-limit
        return max_(weekly_amount - np.ceil(excess), 0)
