from typing import NamedTuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_countable_child_support_expense import (
    counted_child_support_expense,
)
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income import (
    counted_earned_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    is_calculated,
    snap_rounding,
    unless_entered,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income import (
    counted_unearned_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income_person import (
    excludes_account_interest,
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
        counted_earned_income(spm_unit, period, stored_share, stored_rounding),
        counted_earned_income(spm_unit, period, share, rounding),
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


def yearly_gross_test_income(spm_unit, period, parameters):
    """Gross income for the gross income test for a year, with every cent.

    A yearly amount divided by 12 and stored in 32 bits can gain or lose a cent of the
    year. So this adds each person's yearly amount of each source, to the nearest
    cent, in 64 bits.
    """
    person = spm_unit.members
    p = parameters(period).gov.usda.snap.income

    def yearly(population, name):
        by_month = population.entity.get_variable(name).definition_period == MONTH
        amount = population(name, period if by_month else period.this_year)
        times = MONTHS_IN_YEAR if by_month else 1
        return np.round(amount.astype(np.float64) * times, 2)

    # As in snap_gross_test_income.
    full_count = person("is_snap_gross_test_full_income_count_alien", period)
    share = where(full_count, 1, person("snap_income_counted_share", period))
    earner = person("snap_countable_earner", period)
    earned = sum(yearly(person, source) for source in p.sources.earned) * earner
    self_employment = person("snap_gross_self_employment_income_person", period)
    unit_self_employment = spm_unit.sum(self_employment)
    counted_part = spm_unit.sum(self_employment * earner * share) / where(
        unit_self_employment > 0, unit_self_employment, 1
    )
    net_self_employment = yearly(
        spm_unit, "snap_self_employment_income_after_expense_deduction"
    )
    unearned = sum(yearly(person, source) for source in p.sources.unearned)
    if "interest_income" in p.sources.unearned:
        excluded = excludes_account_interest(person, period, parameters)
        unearned = unearned - excluded * yearly(person, "interest_income")
    state = person.household("state_code_str", period)
    excludes_child_support = p.deductions.child_support[state].astype(bool)
    unearned = unearned - excludes_child_support * yearly(
        person, "child_support_expense"
    )
    total = (
        max_(spm_unit.sum(earned * share) + net_self_employment * counted_part, 0)
        + spm_unit.sum(unearned * share)
        + sum(yearly(spm_unit, source) for source in p.sources.unearned_spm_unit)
    )
    return np.round(total, 2)


def is_below_gross_limit(spm_unit, period, parameters, income, limit):
    """Whether gross income is less than a limit that a state prints in whole dollars.

    `income` is snap_gross_test_income: actual income, or income as the state rounds
    it, or an entered amount. The last two are whole cents a month. The comparison is
    to the cent of a year.
    """
    actual = yearly_gross_test_income(spm_unit, period, parameters)
    by_month = np.round(income.astype(np.float64), 2) * MONTHS_IN_YEAR
    yearly_income = where(
        is_calculated(income, actual / MONTHS_IN_YEAR), actual, np.round(by_month, 2)
    )
    p = parameters(period).gov.hhs.tanf.non_cash.income_limit
    state = spm_unit.household("state_code_str", period)
    cents = np.round(limit.astype(np.float64), 2)
    printed_limit = where(
        np.isin(state, p.gross_limit_to_nearest_dollar_states),
        np.floor(cents + 0.5),
        np.ceil(cents),
    )
    return yearly_income < printed_limit * MONTHS_IN_YEAR
