from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_income import (
    monthly_income,
)


class ms_ccpp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Mississippi CCPP based on income"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2026/01/CCPP-Policy-Manual_Final_1142025.pdf#page=25",
        "https://www.mdhs.ms.gov/wp-content/uploads/2026/10/2027-Copayment-Chart.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.income
        countable_income = monthly_income(spm_unit, period)
        monthly_smi = spm_unit("ms_ccpp_smi", period).astype(np.float64)
        return countable_income <= monthly_smi * p.smi_rate

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.ccpp.income
        cents_per_monthly_dollar = MONTHS_IN_YEAR * 100
        income_cents = np.rint(
            monthly_income(spm_unit, period) * cents_per_monthly_dollar
        )
        smi_cents = np.rint(spm_unit("ms_ccpp_smi", period) * cents_per_monthly_dollar)
        # The chart rounds half cents up, including the size-eight ceiling.
        limit_cents = np.floor(smi_cents * p.smi_rate + 0.5)
        return income_cents <= limit_cents
