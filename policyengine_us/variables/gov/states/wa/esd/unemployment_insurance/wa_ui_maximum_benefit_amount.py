from policyengine_us.model_api import *


class wa_ui_maximum_benefit_amount(Variable):
    """Whole-dollar regular benefit balance for the benefit year."""

    value_type = float
    entity = Person
    label = "Washington UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "wa_ui_monetarily_eligible"
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.120"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.esd.unemployment_insurance.mba
        weekly_benefit_amount = person("wa_ui_weekly_benefit_amount", period)
        base_period_wages = person("wa_ui_base_period_wages", period)
        weeks_cap = p.full_benefit_weeks * weekly_benefit_amount
        wages_cap = base_period_wages / p.base_period_wages_divisor
        return np.floor(min_(weeks_cap, wages_cap))
