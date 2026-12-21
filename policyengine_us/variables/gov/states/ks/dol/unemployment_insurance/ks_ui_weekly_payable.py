from policyengine_us.model_api import *


class ks_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Kansas UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ks_ui_monetarily_eligible"
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.partial
        wba = person("ks_ui_weekly_benefit_amount", period)
        earnings = person("ks_ui_gross_weekly_earnings", period)
        reduction = max_(earnings - p.disregard_rate * wba, 0)
        # K.S.A. 44-703(m) limits partial unemployment to earnings below WBA.
        return where(earnings < wba, np.floor(max_(wba - reduction, 0)), 0)
