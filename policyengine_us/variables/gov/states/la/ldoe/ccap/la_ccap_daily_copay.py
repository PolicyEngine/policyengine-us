from policyengine_us.model_api import *


class la_ccap_daily_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP daily co-payment"
    unit = USD
    reference = "https://doe.louisiana.gov/docs/default-source/early-childhood/early-childhood-provider-updates-(march-2026).pdf#page=11"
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
        # The published fee increases at the next band's first whole dollar.
        copay = scale.amounts[0]
        for share, amount in zip(scale.thresholds[1:], scale.amounts[1:]):
            band_start = round_(share * monthly_smi) + 1
            copay = where(income >= band_start, amount, copay)
        return where(waived, 0, where(monthly_smi > 0, copay, scale.amounts[0]))
