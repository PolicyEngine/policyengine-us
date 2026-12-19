from policyengine_us.model_api import *


class wy_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Wyoming UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WY
    reference = ("https://wyoleg.gov/statutes/compress/title27.pdf#page=38",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wy.dws.unemployment_insurance.mba
        weekly_benefit_amount = person("wy_ui_weekly_benefit_amount", period)
        base_period_wages = max_(person("wy_ui_base_period_wages", period), 0)
        # Round to cents so float32 error cannot push an exact WBA multiple
        # past the next ceiling.
        wage_limit = np.round(base_period_wages * p.base_period_wage_rate, 2)
        week_limit = weekly_benefit_amount * p.max_weeks
        lower_limit = min_(wage_limit, week_limit)
        # W.S. 27-3-304 rounds the result up to a multiple of the WBA.
        return np.ceil(lower_limit / weekly_benefit_amount) * weekly_benefit_amount
