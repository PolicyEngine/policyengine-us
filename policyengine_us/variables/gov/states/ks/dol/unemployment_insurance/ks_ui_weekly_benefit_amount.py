from policyengine_us.model_api import *


class ks_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Kansas UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.wba
        high_quarter_wages = person("ks_ui_high_quarter_wages", period)
        # Recover whole cents first. In single precision, 4.25% of $6,376.47, or
        # $270.999975, becomes $271.
        high_quarter_cents = np.round(high_quarter_wages.astype(np.float64) * 100)
        # The rate has four decimals, so rounding to six drops only float error.
        uncapped_amount = np.round(high_quarter_cents * p.rate, 6) / 100
        # K.S.A. 44-704(b): apply the bounds, then drop any fractional dollar.
        return np.floor(clip(uncapped_amount, p.min, p.max))
