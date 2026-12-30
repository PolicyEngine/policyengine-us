from typing import NamedTuple

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.non_cash.tanf_non_cash_fpg import (
    tanf_non_cash_fpg_amounts,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_countable_child_support_expense import (
    counted_child_support_expense,
)
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income import (
    counted_earned_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    ROUND_TO_CENTS,
    is_calculated,
    keep_cents,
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


def gross_test_share(person, period):
    """The part of each member's income that counts in the gross income test."""
    # Certain states count the full income of certain ineligible aliens
    # under the gross income test while prorating it under the net
    # income test. Their child support payments count in full as well.
    full_count = person("is_snap_gross_test_full_income_count_alien", period)
    return where(full_count, 1, person("snap_income_counted_share", period))


def gross_test_income(spm_unit, period, parameters, share):
    """Gross income for a gross income test, with each member's income at `share`."""
    rounding = snap_rounding(spm_unit, period, parameters)

    def tested(rounding):
        return recounted_gross_income(
            spm_unit, period, parameters, share, rounding
        ).total

    # 7 USC 2014(c) bars a household whose income exceeds the limit. One
    # whose actual income is at the limit doesn't, though rounding two of
    # its amounts up can add a dollar. Where amounts round to the nearest
    # cent, actual income counts: two that round down can hide a cent.
    actual = tested(keep_cents(rounding))
    return where(
        rounding.amount == ROUND_TO_CENTS, actual, min_(tested(rounding), actual)
    )


def yearly_gross_test_income(spm_unit, period, parameters, share):
    """Gross income for a gross income test for a year, with every cent.

    A sum of monthly amounts stored in 32 bits can gain or lose a cent of the year. So
    this recovers each source's annual cents before adding in 64 bits. At $98,304
    a year or more, one amount can still be a cent off.
    """
    person = spm_unit.members
    p = parameters(period).gov.usda.snap.income

    def yearly(population, name):
        amount = population(name, period).astype(np.float64)
        rounded = np.round(amount * MONTHS_IN_YEAR, 2)
        # Recover the first annual cent that reproduces the stored monthly value.
        candidates = (rounded, rounded + 0.01, rounded - 0.01)
        return select(
            [
                value.astype(np.float32) / MONTHS_IN_YEAR == amount
                for value in candidates
            ],
            candidates,
            default=rounded,
        )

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
    # Count each owner's profits separately only when no costs were deducted
    # and net matches gross for both the month and the year. A deduction of
    # a few cents a year can pass the monthly comparison.
    unit_net = spm_unit("snap_self_employment_income_after_expense_deduction", period)
    year = period.this_year
    deduction = spm_unit("snap_self_employment_expense_deduction", year)
    annual_net = spm_unit("snap_self_employment_income_after_expense_deduction", year)
    annual_gross = add(spm_unit, year, ["snap_gross_self_employment_income_person"])
    unchanged = (
        is_calculated(unit_net, unit_self_employment)
        & (deduction == 0)
        & (annual_net == annual_gross.astype(np.float32))
    )

    # Adding two monthly profits in 32 bits can lose an annual cent.
    # Use the annual components only if both are positive and their
    # monthly sum reproduces the owner's stored gross profit.
    regular = person("self_employment_income_before_lsr", year)
    sstb = person("sstb_self_employment_income_before_lsr", year)
    monthly_sum = person("self_employment_income_before_lsr", period).astype(
        np.float32
    ) + person("sstb_self_employment_income_before_lsr", period).astype(np.float32)
    owner_profit = where(
        (regular > 0) & (sstb > 0) & (self_employment == monthly_sum),
        np.round(regular.astype(np.float64), 2) + np.round(sstb.astype(np.float64), 2),
        yearly(person, "snap_gross_self_employment_income_person"),
    )
    counted_self_employment = where(
        unchanged,
        spm_unit.sum(owner_profit * earner * share),
        net_self_employment * counted_part,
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
        max_(spm_unit.sum(earned * share) + counted_self_employment, 0)
        + spm_unit.sum(unearned * share)
        + sum(yearly(spm_unit, source) for source in p.sources.unearned_spm_unit)
    )
    return np.round(total, 2)


def is_below_gross_limit(spm_unit, period, parameters, income, limit, share):
    """Whether gross income is less than a limit that a state prints in whole dollars.

    `income` is gross_test_income with each member's income at `share`: actual
    income, or income as the state rounds it, or an entered amount. The last two are
    whole cents a month. The comparison is to the cent of a year.
    """
    actual = yearly_gross_test_income(spm_unit, period, parameters, share)
    by_month = np.round(income.astype(np.float64), 2) * MONTHS_IN_YEAR
    yearly_income = where(
        is_calculated(income, actual / MONTHS_IN_YEAR), actual, np.round(by_month, 2)
    )
    p = parameters(period).gov.hhs.tanf.non_cash.income_limit
    state = spm_unit.household("state_code_str", period)

    def printed(amount):
        cents = np.round(amount.astype(np.float64), 2)
        return where(
            np.isin(state, p.gross_limit_to_nearest_dollar_states),
            np.floor(cents + 0.5),
            np.ceil(cents),
        )

    # The table rounds the whole percentage up to eight or ten people, and adds one
    # rounded amount for each more.
    additional_people = max_(
        spm_unit("tanf_non_cash_unit_size", period) - p.gross_limit_rounded_size, 0
    )
    # It counts only above eight people, where the steps of HHS's 2016 table are equal.
    _, additional_fpg = tanf_non_cash_fpg_amounts(spm_unit, period, parameters)
    fpg = spm_unit("tanf_non_cash_fpg", period)
    rate = limit / where(fpg > 0, fpg, 1)
    increment = rate * additional_fpg / MONTHS_IN_YEAR
    printed_limit = printed(
        limit - additional_people * increment
    ) + additional_people * printed(increment)
    return yearly_income < printed_limit * MONTHS_IN_YEAR
