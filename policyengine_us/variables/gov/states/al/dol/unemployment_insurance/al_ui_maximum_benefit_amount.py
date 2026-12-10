from policyengine_us.model_api import *


class al_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Alabama UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "al_ui_monetarily_eligible"
    reference = "https://alaleg.gov/code-of-alabama?section=25-4-74"

    def formula(person, period, parameters):
        wba_limit = person("al_ui_max_weeks", period) * person(
            "al_ui_weekly_benefit_amount", period
        )
        wage_limit = (
            person("al_ui_base_period_wages", period)
            * parameters(
                period
            ).gov.states.al.dol.unemployment_insurance.mba.base_period_wage_rate
        )
        return np.floor(min_(wba_limit, wage_limit) + 0.5)
