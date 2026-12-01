from policyengine_us.model_api import *


class ma_ccfa_base_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Massachusetts Child Care Financial Assistance (CCFA) parent base copay"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=76",
        "https://web.archive.org/web/20250902041737/https://www.mass.gov/doc/parent-fee-chart-fy2025/download",
        "https://www.mass.gov/doc/parent-fee-chart-fy2026/download",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.copay.fee_level

        # Step 1: Get the family's copay level
        copay_level = spm_unit("ma_ccfa_copay_level", period)

        # Step 2: Get the fee percentage for that level
        fee_percentage = p.fee_percentages[copay_level]

        # Step 3: Calculate fee on income above poverty. The chart
        # subtracts the FPG "found as the upper income limit of Fee
        # Level 1", i.e., rounded to the nearest dollar (half up).
        income = spm_unit("ma_ccfa_countable_income", period)
        chart_fpg = spm_unit("ma_ccfa_copay_chart_fpg", period)
        income_above_chart_fpg = max_(income - chart_fpg, 0)
        exact_fpg = spm_unit("ma_ccfa_fpg", period)

        return where(income <= exact_fpg, 0, income_above_chart_fpg * fee_percentage)
