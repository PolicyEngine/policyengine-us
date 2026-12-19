from policyengine_us.model_api import *


class ks_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Kansas UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://web.archive.org/web/20261012205901id_/https://www.dol.ks.gov/home/showpublisheddocument/1723/639209267075730000#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.mba
        wba = person("ks_ui_weekly_benefit_amount", period)
        bpw = max_(person("ks_ui_base_period_wages", period), 0)
        # K.S.A. 44-704(g) allows 26 times the WBA and 44-704(j) limits the
        # benefit weeks; KDOL's notice multiplies the WBA by the lower count.
        weeks = min_(p.wba_multiplier, person("ks_ui_max_weeks", period))
        return np.floor(min_(weeks * wba, p.bpw_fraction * bpw))
