from policyengine_us.model_api import *


class wi_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "wi_ui_monetarily_eligible"
    reference = (
        # PDF pages 24-25
        "https://docs.legis.wisconsin.gov/statutes/statutes/108.pdf#page=24",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dwd.unemployment_insurance.mba
        weekly_rate = person("wi_ui_weekly_benefit_amount", period)
        base_period_wages = person("wi_ui_base_period_wages", period)
        wage_share = np.floor(
            base_period_wages.astype(np.float64) * p.base_period_wages_share
        )
        return min_(p.weekly_benefit_multiplier * weekly_rate, wage_share)
