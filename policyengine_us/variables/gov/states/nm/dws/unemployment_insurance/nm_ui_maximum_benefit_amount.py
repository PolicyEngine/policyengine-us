from policyengine_us.model_api import *


class nm_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "New Mexico UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nm_ui_monetarily_eligible"
    reference = "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=10"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance
        wba = person("nm_ui_weekly_benefit_amount", period)
        allowance = person("nm_ui_dependent_allowance", period)
        base_period_wages = person("nm_ui_base_period_wages", period)
        weekly_amount_cap = p.mba.max_weeks * (wba + allowance)
        wage_cap = p.mba.base_period_wages_share * base_period_wages
        # § 51-1-4(F) rounds only Subsection B and C benefits, not this total.
        return min_(weekly_amount_cap, wage_cap)
