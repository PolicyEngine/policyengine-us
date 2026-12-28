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

    # Per Section 1101: Countable income = Countable earned + Gross unearned
    def formula(spm_unit, period, parameters):
        earned = spm_unit("wy_power_countable_earned_income", period)
        member = spm_unit.members("wy_power_unit_member", period)
        unearned = spm_unit.members("wy_power_gross_unearned_income", period)
        return earned + spm_unit.sum(unearned * member)
