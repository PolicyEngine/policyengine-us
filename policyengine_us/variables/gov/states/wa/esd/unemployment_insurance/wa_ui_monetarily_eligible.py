from policyengine_us.model_api import *


class wa_ui_monetarily_eligible(Variable):
    """Standard base-year hours and second benefit-year requalification."""

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Washington Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=50.04.030"

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.wa.esd.unemployment_insurance.eligibility
        base_period_hours = person("wa_ui_base_period_hours", period)
        includes_pre_claim_wages = person(
            "wa_ui_base_period_includes_pre_claim_wages", period
        )
        wages_since_separation = person(
            "wa_ui_wages_since_prior_claim_separation", period
        )
        weekly_benefit_amount = person("wa_ui_weekly_benefit_amount", period)
        minimum_requalifying_wages = (
            p.requalification_wba_multiple * weekly_benefit_amount
        )
        meets_hours_test = base_period_hours >= p.min_base_period_hours
        requalifies = (wages_since_separation > 0) & (
            wages_since_separation >= minimum_requalifying_wages
        )
        return meets_hours_test & (~includes_pre_claim_wages | requalifies)
