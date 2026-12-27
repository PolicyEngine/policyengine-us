from policyengine_us.model_api import *


class wi_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/108/05/1/r"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dwd.unemployment_insurance.wba
        high_quarter_wages = person("wi_ui_high_quarter_wages", period)
        weekly_rate = np.floor(high_quarter_wages.astype(np.float64) * p.rate)
        return where(weekly_rate >= p.min_amount, min_(weekly_rate, p.max_amount), 0)
