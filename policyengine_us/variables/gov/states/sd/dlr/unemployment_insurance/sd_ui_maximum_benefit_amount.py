from policyengine_us.model_api import *


class sd_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "South Dakota UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Statutes/Statute/61-6-8"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance.mba
        base_period_wages = person("sd_ui_base_period_wages", period)
        wba = person("sd_ui_weekly_benefit_amount", period)
        return np.floor(
            min_(p.base_period_wages_share * base_period_wages, p.max_weeks * wba)
        )
