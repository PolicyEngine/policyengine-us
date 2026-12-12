from policyengine_us.model_api import *


class sd_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "South Dakota UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Statutes/Statute/61-6-2"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance.wba
        high_quarter_wages = person("sd_ui_high_quarter_wages", period)
        return clip(
            np.floor(high_quarter_wages / p.divisor), p.min_amount, p.max_amount
        )
