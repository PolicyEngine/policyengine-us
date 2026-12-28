from policyengine_us.model_api import *


class ma_ccfa_copay_level(Variable):
    value_type = int
    entity = SPMUnit
    label = "Massachusetts CCFA copay level"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://web.archive.org/web/20250902041737/https://www.mass.gov/doc/parent-fee-chart-fy2025/download",
        "https://www.mass.gov/doc/parent-fee-chart-fy2026/download",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.copay.fee_level
        income = spm_unit("ma_ccfa_countable_income", period)
        family_size = spm_unit("ma_ccfa_family_size", period.this_year)
        capped_size = np.clip(family_size, 2, 12)
        chart_fpg = spm_unit("ma_ccfa_copay_chart_fpg", period)
        exact_fpg = spm_unit("ma_ccfa_fpg", period)

        # Each paid level covers one more bracket width of monthly income.
        bracket_width = p.income_bracket_width[capped_size]
        income_above_chart_fpg = max_(0, income - chart_fpg)
        fee_level = 1 + np.ceil(income_above_chart_fpg / bracket_width)

        return where(income <= exact_fpg, 1, min_(fee_level, p.maximum_level))
