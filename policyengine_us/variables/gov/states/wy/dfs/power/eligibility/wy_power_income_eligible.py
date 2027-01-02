from policyengine_us.model_api import *


class wy_power_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER income eligible"
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/table-ii-power-income-limits/",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1100-extended-menu/",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        # Manual §1101(E)(7) compares income before payment rounding.
        # Note: The "Maximum Earned Income Limit" in Table II equals
        # payment_standard + earned_income_disregard, which is the
        # break-even point for earned-income-only households.
        countable_income = spm_unit("wy_power_countable_income", period)
        payment_standard = spm_unit("wy_power_payment_standard", period)
        # Compare cents so floating-point noise cannot make equality pass.
        income_cents = np.rint(countable_income.astype(np.float64) * 100)
        standard_cents = np.rint(payment_standard.astype(np.float64) * 100)
        return income_cents < standard_cents
