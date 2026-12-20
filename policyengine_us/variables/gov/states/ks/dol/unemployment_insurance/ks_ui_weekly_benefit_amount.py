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
        # K.S.A. 44-704(b): apply the bounds, then drop any fractional dollar.
        return np.floor(clip(high_quarter_wages * p.rate, p.min, p.max))
