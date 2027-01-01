from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_military_retirement_income import (
    family_size,
)
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_income import (
    monthly_income as countable_income,
)


class ms_ccpp_income_based_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Mississippi CCPP monthly income-based co-payment"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2026/01/CCPP-Policy-Manual_Final_1142025.pdf#page=41",
        # PDF pages 1-3
        "https://www.mdhs.ms.gov/wp-content/uploads/2026/10/2027-Copayment-Chart.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        # Estimate the fee where the FY 2027 chart does not supply a row.
        p = parameters(period).gov.states.ms.dhs.ccpp.copay
        p_income = parameters(period).gov.states.ms.dhs.ccpp.income
        monthly_income = max_(countable_income(spm_unit, period), 0)
        fee_scale_size = min_(family_size(spm_unit, period), p.max_family_size)
        monthly_smi = spm_unit("ms_ccpp_smi", period)
        very_low_income = (
            monthly_income <= monthly_smi * p_income.very_low_income_smi_rate
        )
        copay_rate = where(
            very_low_income,
            p.rate.very_low_income.calc(fee_scale_size),
            p.rate.low_income.calc(fee_scale_size),
        )
        return monthly_income * copay_rate

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.copay
        size = family_size(spm_unit, period)
        rows = np.asarray(p.fee_scale_income_rows)
        first_size = 2
        last_size = first_size + len(rows) - 1
        size_index = clip(size, first_size, last_size) - first_size
        first_paid_row, higher_rate_row, end = rows[size_index].T

        monthly_income = countable_income(spm_unit, period)
        annual_income = np.round(monthly_income * MONTHS_IN_YEAR, 2)
        row_income = np.floor(annual_income / 1_000) * 1_000
        rate_size = min_(size, p.max_family_size)
        rate = where(
            row_income < higher_rate_row,
            p.rate.very_low_income.calc(rate_size),
            p.rate.low_income.calc(rate_size),
        )
        fee = np.round(row_income * rate / MONTHS_IN_YEAR, 2)
        in_chart = (size >= first_size) & (size <= last_size) & (annual_income < end)
        return where(
            in_chart,
            where(row_income >= first_paid_row, fee, 0),
            ms_ccpp_income_based_copay.formula(spm_unit, period, parameters),
        )

    formula_2027_10_01 = formula
