from policyengine_us.model_api import *


class wy_power_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1100-extended-menu/",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=5",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        # Per Section 1101: Countable earned = Gross earned - Disregard
        member = spm_unit.members("wy_power_unit_member", period)
        earnings = spm_unit.members("tanf_gross_earned_income", period)
        gross_earned = spm_unit.sum(earnings * member)
        disregard = spm_unit("wy_power_earned_income_disregard", period)
        return max_(gross_earned - disregard, 0)
