from policyengine_us.model_api import *


def _apply_ssi_exclusions_monthly(
    earned_income: ArrayLike,
    unearned_income: ArrayLike,
    parameters: ParameterNode,
    period: Period,
    general_exclusion: ArrayLike = None,
    impairment_work_expense: ArrayLike = 0,
    blind_work_expense: ArrayLike = 0,
) -> ArrayLike:
    """
    Applies standard SSI income exclusions to one month's earned and unearned
    income, returning that month's countable income. This follows
    20 CFR §§ 416.1112 and 416.1124:
      1) Subtract $20 'general' exclusion from unearned (or from earned if unearned < 20).
      2) Subtract $65 'earned' exclusion from any remaining earned income.
      3) Exclude 50% of the remainder of earned income.
    """
    p = parameters(period).gov.ssa.ssi.income.exclusions
    general_exclusion = p.general if general_exclusion is None else general_exclusion

    # Step 1: Subtract general exclusion from unearned first
    applied_general = min_(general_exclusion, unearned_income)
    countable_unearned = unearned_income - applied_general

    # The remainder of the general exclusion (if unearned < 20) applies to earned
    leftover_general = general_exclusion - applied_general
    total_earned_excl = p.earned + leftover_general

    # Impairment expenses come before the one-half exclusion; blind work
    # expenses come after it (20 CFR 418.3325(b)(5)–(7)).
    earned_before_half_exclusion = max_(
        earned_income - total_earned_excl - impairment_work_expense, 0
    )
    countable_earned = max_(
        earned_before_half_exclusion * (1.0 - p.earned_share) - blind_work_expense, 0
    )

    return countable_unearned + countable_earned


def _apply_ssi_exclusions(
    earned_income: ArrayLike,
    unearned_income: ArrayLike,
    parameters: ParameterNode,
    period: Period,
    general_exclusion: ArrayLike = None,
    monthly: bool = False,
) -> ArrayLike:
    """
    Applies the standard SSI income exclusions to annual earned and unearned
    income, treating each month as one-twelfth of the year, and returns
    annual countable income. The exclusions are monthly amounts, so this
    converts annual -> monthly, applies them, then goes back to annual.
    """
    if monthly:
        return _apply_ssi_exclusions_monthly(
            earned_income, unearned_income, parameters, period, general_exclusion
        )
    monthly_countable = _apply_ssi_exclusions_monthly(
        earned_income / MONTHS_IN_YEAR,
        unearned_income / MONTHS_IN_YEAR,
        parameters,
        period,
        general_exclusion,
    )
    return monthly_countable * MONTHS_IN_YEAR
