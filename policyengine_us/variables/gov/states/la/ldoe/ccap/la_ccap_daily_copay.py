from policyengine_us.model_api import *


class la_ccap_daily_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP daily co-payment"
    unit = USD
    reference = "https://www.louisianabelieves.com/docs/default-source/early-childhood/ccap-sliding-fee-scale.pdf"
    defined_for = "la_ccap_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.la.ldoe.ccap
        waived = spm_unit("la_ccap_copay_waived", period)
        income = max_(spm_unit("la_ccap_countable_income", period), 0)
        monthly_smi = spm_unit("la_ccap_smi", period)
        smi_share = where(monthly_smi > 0, income / monthly_smi, 0)
        return where(waived, 0, p.copay.daily_amount.calc(smi_share))

    def formula_2024_02_01(spm_unit, period, parameters):
        scale = parameters(period).gov.states.la.ldoe.ccap.copay.daily_amount
        waived = spm_unit("la_ccap_copay_waived", period)
        income = max_(spm_unit("la_ccap_countable_income", period), 0)
        monthly_smi = spm_unit("la_ccap_smi", period)
        # Each share after the first is the inclusive top of the prior band.
        copay = scale.amounts[0]
        for share, amount in zip(scale.thresholds[1:], scale.amounts[1:]):
            band_top = round_(share * monthly_smi)
            copay = where(income > band_top, amount, copay)
        return where(waived, 0, where(monthly_smi > 0, copay, scale.amounts[0]))
