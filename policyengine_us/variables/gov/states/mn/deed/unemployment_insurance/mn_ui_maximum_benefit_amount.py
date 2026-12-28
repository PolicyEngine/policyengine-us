from policyengine_us.model_api import *


class mn_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Minnesota UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mn_ui_monetarily_eligible"
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/268.07#stat.268.07.2a",
        "https://www.revisor.mn.gov/statutes/2026/cite/268.034",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.deed.unemployment_insurance.mba
        base_period_wages = person("mn_ui_base_period_wages", period).astype(float)
        weekly_benefit_amount = person("mn_ui_weekly_benefit_amount", period)
        wages_cap = max_(base_period_wages, 0) * p.base_period_wages_share
        weeks_cap = weekly_benefit_amount * p.weekly_benefit_multiplier
        return np.floor(min_(wages_cap, weeks_cap))
