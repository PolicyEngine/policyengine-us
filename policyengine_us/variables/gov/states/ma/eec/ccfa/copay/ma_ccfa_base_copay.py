from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_countable_income import (
    own_countable_income,
)


class ma_ccfa_base_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Massachusetts Child Care Financial Assistance (CCFA) parent base copay"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleII/Chapter15D/Section2",
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=76",
        "https://web.archive.org/web/20250902041737/https://www.mass.gov/doc/parent-fee-chart-fy2025/download",
        "https://www.mass.gov/doc/parent-fee-chart-fy2026/download",
        "https://www.mass.gov/doc/fy27-parent-fee-chart/download",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.copay.fee_level

        # Step 1: Get the family's copay level
        copay_level = spm_unit("ma_ccfa_copay_level", period)

        # Step 2: Get the fee percentage for that level
        fee_percentage = p.fee_percentages[copay_level]

        # Step 3: Calculate fee on income above poverty. Step 4 of the
        # chart subtracts "the FPG for the family size", which it prints
        # rounded to the nearest dollar (half up). Section 2(e) sets the
        # same base for families larger than the chart covers.
        income = own_countable_income(spm_unit, period, parameters)
        fpg = spm_unit("ma_ccfa_fpg", period)
        income_above_fpg = max_(income - np.floor(fpg + 0.5), 0)

        return where(income <= fpg, 0, income_above_fpg * fee_percentage)
