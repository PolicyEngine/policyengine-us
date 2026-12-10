from policyengine_us.model_api import *


class ks_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Kansas UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.mba
        wba = person("ks_ui_weekly_benefit_amount", period)
        bpw = max_(person("ks_ui_base_period_wages", period), 0)
        return np.floor(min_(p.wba_multiplier * wba, p.bpw_fraction * bpw))
