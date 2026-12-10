from policyengine_us.model_api import *


class ak_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI weekly benefit amount excluding dependents"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://web.archive.org/web/20260115235544id_/https://codes.findlaw.com/ak/title-23-labor-and-workers-compensation/ak-st-sect-23-20-350/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.wba
        wages = person("ak_ui_adjusted_base_period_wages", period)
        increments = np.floor((wages - 2_500) / p.wage_increment)
        return min_(p.min_amount + increments * p.benefit_increment, p.max_amount)
