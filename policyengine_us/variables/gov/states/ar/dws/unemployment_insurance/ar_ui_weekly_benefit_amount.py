from policyengine_us.model_api import *


class ar_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Arkansas UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        "https://getpocketlaw.com/law/state_arkansas/section-11-10-502-weekly-benefit-amount_4cb668e40770",
        "https://dws.arkansas.gov/wp-content/uploads/UI-Handbook-2026-Final.pdf#page=6",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dws.unemployment_insurance.wba
        base_period_wages = max_(person("ar_ui_base_period_wages", period), 0)
        unbounded_amount = np.floor(base_period_wages / p.divisor)
        return min_(max_(unbounded_amount, p.min), p.max)
