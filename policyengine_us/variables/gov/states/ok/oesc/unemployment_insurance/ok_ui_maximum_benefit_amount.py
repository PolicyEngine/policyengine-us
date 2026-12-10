from policyengine_us.model_api import *


class ok_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ok_ui_monetarily_eligible"
    reference = "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.rtf"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.mba
        wba_limit = person("ok_ui_max_weeks", period) * person(
            "ok_ui_weekly_benefit_amount", period
        )
        wage_limit_cents = (
            np.round(person("ok_ui_base_period_wages", period) * 100).astype(int)
            * p.base_period_wage_percentage
        )
        wage_limit = wage_limit_cents // 100
        return min_(min_(wba_limit, p.average_annual_wage_cap), wage_limit)
