from policyengine_us.model_api import *


class ma_eaedc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Massachusetts EAEDC based on income"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=47"
    )

    def formula(spm_unit, period, parameters):
        standard = spm_unit("ma_eaedc_standard_assistance", period)
        net_income = spm_unit("ma_eaedc_net_income", period)
        return net_income <= standard

    def formula_2025_04_01(spm_unit, period, parameters):
        standard_assistance = spm_unit("ma_eaedc_standard_assistance", period)
        # Income after deductions as applied in the net income test
        net_income = spm_unit("ma_eaedc_net_income", period)
        # Compare whole cents so float32 sums at the standard remain eligible.
        income_cents = np.rint(net_income.astype(np.float64) * 100)
        standard_cents = np.rint(standard_assistance.astype(np.float64) * 100)
        return income_cents <= standard_cents
