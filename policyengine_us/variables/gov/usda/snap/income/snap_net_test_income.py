from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_excess_shelter_expense_deduction import (
    excess_shelter_expense_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_countable_child_support_expense import (
    counted_child_support_expense,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_dependent_care_deduction import (
    dependent_care_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_earned_income_deduction import (
    earned_income_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_excess_medical_expense_deduction import (
    excess_medical_expense_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income import (
    counted_earned_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    keep_cents,
    round_net_income,
    rounds_any_step,
    snap_rounding,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income import (
    counted_unearned_income,
)


class snap_net_test_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP net income for the net income test"
    documentation = (
        "Net income compared with the net income limit: income as the state "
        "rounds it, or actual income if that is lower."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#c",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        net_income = spm_unit("snap_net_income", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        rounds = rounds_any_step(rounding)
        if not np.any(rounds):
            return net_income
        share = spm_unit.members("snap_income_counted_share", period)
        standard_deduction = spm_unit("snap_standard_deduction", period)

        def net(rounding):
            earned = counted_earned_income(spm_unit, period, share, rounding)
            unearned = counted_unearned_income(
                spm_unit, period, parameters, share, rounding
            )
            pre_shelter = max_(
                earned
                + unearned
                - earned_income_deduction(earned, period, parameters, rounding)
                - standard_deduction
                - dependent_care_deduction(spm_unit, period, parameters, rounding)
                - counted_child_support_expense(spm_unit, period, share, rounding)
                - excess_medical_expense_deduction(
                    spm_unit, period, parameters, rounding
                ),
                0,
            )
            shelter = excess_shelter_expense_deduction(
                spm_unit, period, parameters, pre_shelter, rounding
            )
            return max_(pre_shelter - shelter, 0)

        # 7 USC 2014(c) bars a household whose income exceeds the limit. One
        # whose actual income is at the limit doesn't, though rounding its
        # amounts can add a dollar or two.
        rounded = round_net_income(net(rounding), rounding)
        actual = np.round(net(keep_cents(rounding)), 2)
        return net_income - rounds * max_(rounded - actual, 0)
