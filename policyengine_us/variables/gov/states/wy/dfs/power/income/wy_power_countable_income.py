from policyengine_us.model_api import *


class wy_power_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1100-extended-menu/",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=5",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        income = add(
            spm_unit,
            period,
            ["wy_power_countable_earned_income", "wy_power_gross_unearned_income"],
        )
        # Float32 income can land just above or below an exact whole dollar.
        whole_dollars = np.rint(income)
        at_whole_dollar = np.isclose(
            income, whole_dollars, atol=0, rtol=np.finfo(np.float32).eps
        )
        return where(at_whole_dollar, whole_dollars, income)
