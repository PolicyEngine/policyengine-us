from policyengine_us.model_api import *


class wy_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Wyoming UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=37",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wy.dws.unemployment_insurance.wba
        high_quarter_wages = max_(person("wy_ui_high_quarter_wages", period), 0)
        unbounded_amount = np.floor(high_quarter_wages * p.high_quarter_rate)
        return min_(max_(unbounded_amount, p.min_amount), p.max_amount)
