from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ar_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Arkansas UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ar_ui_monetarily_eligible"
    reference = (
        "https://getpocketlaw.com/law/state_arkansas/section-11-10-214-unemployment_25541b6b1f86",
        "https://getpocketlaw.com/law/state_arkansas/section-11-10-503-weekly-benefits-for-partial-unemployment_d56b00187a03",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dws.unemployment_insurance.partial
        weekly_benefit_amount = person("ar_ui_weekly_benefit_amount", period)
        gross_weekly_earnings = max_(person("ar_ui_gross_weekly_earnings", period), 0)
        # Work in whole cents before rounding down.
        benefit_cents = whole_cents(weekly_benefit_amount)
        disregard_cents = np.round(p.disregard_rate * benefit_cents, 6)
        reduction_cents = max_(whole_cents(gross_weekly_earnings) - disregard_cents, 0)
        # § 11-10-503(b) rounds a fractional partial benefit downward.
        return np.floor(max_(benefit_cents - reduction_cents, 0) / 100)
