from policyengine_us.model_api import *


class ct_tfa_recipient_within_income_limit(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Connecticut TFA recipient earnings within the monthly limit"
    definition_period = MONTH
    reference = "https://cga.ct.gov/current/pub/chap_319s.htm#sec_17b-112"
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa
        gross_earnings = add(spm_unit, period, ["tanf_gross_earned_income"])
        fpg = spm_unit("ct_tfa_fpg", period)

        fpg_limit = p.income.recipient.income_limit_rate * fpg
        if p.payment.round_standards:
            fpg_limit = np.ceil(fpg_limit)
        return gross_earnings <= fpg_limit
