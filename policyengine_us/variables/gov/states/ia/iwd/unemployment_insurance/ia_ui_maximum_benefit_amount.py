from policyengine_us.model_api import *


class ia_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ia_ui_monetarily_eligible"
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.iwd.unemployment_insurance.mba
        base = person("ia_ui_base_period_wages", period)
        wba = person("ia_ui_weekly_benefit_amount", period)
        return min_(p.base_period_wages_share * base, p.max_weeks * wba)
