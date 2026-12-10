from policyengine_us.model_api import *


class me_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Maine UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = ("https://www.legislature.maine.gov/statutes/26/title26sec1191.html",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.mba
        wba = person("me_ui_weekly_benefit_amount", period)
        wages = max_(person("me_ui_base_period_wages", period), 0)
        regular_cap = min_(wba * p.max_weeks, np.round(wages * p.wage_share))
        supplemental = person("me_ui_dependent_allowance", period) * p.max_weeks
        return max_(regular_cap, p.exhaustion_floor) + supplemental
