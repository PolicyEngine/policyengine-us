from typing import NamedTuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_countable_child_support_expense import (
    counted_child_support_expense,
)
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income import (
    counted_earned_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    snap_rounding,
    unless_entered,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income import (
    counted_unearned_income,
)


class SnapGrossIncome(NamedTuple):
    earned: np.ndarray
    child_support: np.ndarray
    # Child support that the state subtracts from gross income.
    excluded_child_support: np.ndarray
    total: np.ndarray


def recounted_gross_income(spm_unit, period, parameters, share, rounding):
    """Gross income with each member's income at `share`, rounded by `rounding`.

    Each amount that was entered directly stays as entered. This follows
    snap_gross_income: snap_earned_income + snap_unearned_income
    - snap_child_support_gross_income_deduction.
    """
    stored_share = spm_unit.members("snap_income_counted_share", period)
    stored_rounding = snap_rounding(spm_unit, period, parameters)

    stored_earned = spm_unit("snap_earned_income", period)
    earned = unless_entered(
        stored_earned,
        counted_earned_income(
            spm_unit, period, parameters, stored_share, stored_rounding
        ),
        counted_earned_income(spm_unit, period, parameters, share, rounding),
    )
    stored_unearned = spm_unit("snap_unearned_income", period)
    unearned = unless_entered(
        stored_unearned,
        counted_unearned_income(
            spm_unit, period, parameters, stored_share, stored_rounding
        ),
        counted_unearned_income(spm_unit, period, parameters, share, rounding),
    )
    stored_child_support = spm_unit("snap_countable_child_support_expense", period)
    child_support = unless_entered(
        stored_child_support,
        counted_child_support_expense(spm_unit, period, stored_share, stored_rounding),
        counted_child_support_expense(spm_unit, period, share, rounding),
    )
    # States that exclude child support from gross income (7 CFR 273.9(c)(17)).
    state = spm_unit.household("state_code_str", period)
    excludes = parameters(period).gov.usda.snap.income.deductions.child_support[state]
    stored_excluded = spm_unit("snap_child_support_gross_income_deduction", period)
    excluded = unless_entered(
        stored_excluded, excludes * stored_child_support, excludes * child_support
    )
    total = unless_entered(
        spm_unit("snap_gross_income", period),
        stored_earned + stored_unearned - stored_excluded,
        earned + unearned - excluded,
    )
    return SnapGrossIncome(earned, child_support, excluded, total)
