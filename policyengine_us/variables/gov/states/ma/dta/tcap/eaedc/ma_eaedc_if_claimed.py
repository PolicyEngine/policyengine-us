from policyengine_us.model_api import *


class ma_eaedc_if_claimed(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC benefit amount if claimed"
    unit = USD
    definition_period = MONTH
    defined_for = "ma_eaedc_eligible"
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=61"
    )

    def formula(spm_unit, period, parameters):
        standard = spm_unit("ma_eaedc_standard_assistance", period)
        net_income = spm_unit("ma_eaedc_net_income", period)
        return max_(standard - net_income, 0)

    def formula_2025_04_01(spm_unit, period, parameters):
        standard = spm_unit("ma_eaedc_standard_assistance", period)
        net_income = spm_unit("ma_eaedc_net_income", period)
        standard_cents = np.rint(standard.astype(np.float64) * 100)
        income_cents = np.rint(net_income.astype(np.float64) * 100)
        return max_(standard_cents - income_cents, 0) / 100
