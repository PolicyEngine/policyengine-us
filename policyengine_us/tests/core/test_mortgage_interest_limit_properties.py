"""Check vectorized mortgage helpers against 2017 Pub. 936 Table 1.

Python is needed to compare the pure helpers with an independent transcription
of form lines 3-8 over random NumPy inputs and to check mathematical invariants;
YAML household examples cannot provide that coverage. These tests create no
Simulation and do not explicitly construct tax-benefit models; the normal
package import initializes its existing shared reference model. Each property
uses at most 200 examples.

The reference assumes no pre-1987 grandfathered debt and, like the modeled
inputs, only mortgages used to acquire the home. Acquisition debt above the
line 6 limit can be home-equity debt under Figure A note 3. Home values are
assumed at least as large as their mortgages, so the FMV limit does not bind.
Source: https://www.irs.gov/pub/irs-prior/p936--2017.pdf, page 11.
"""

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us.variables.household.expense.tax_unit.mortgage_interest_structure import (
    _deductible_share,
    _limited_mortgage_balance,
    _qualified_loan_limit,
)


BALANCE = st.integers(min_value=0, max_value=5_000_000)
VINTAGE = st.sampled_from((0, 2015, 2017, 2018, 2020, 2026))
MORTGAGES = st.lists(
    st.tuples(BALANCE, BALANCE, VINTAGE, VINTAGE),
    min_size=1,
    max_size=16,
)
CAPS = ((1_000_000, 100_000, 750_000), (500_000, 50_000, 375_000))


def _mortgage_arrays(mortgages):
    """Use floating arrays, as in vectorized policy calculations."""
    first, second, first_year, second_year = np.asarray(mortgages).T
    return (
        first.astype(float),
        second.astype(float),
        first_year,
        second_year,
    )


def _table_1_qualified_loan_limit(total_balance, acquisition_cap, home_equity_cap):
    """Independent transcription of 2017 Pub. 936 Table 1 lines 1-8."""
    line_1 = np.zeros_like(total_balance)  # No pre-1987 grandfathered debt.
    line_2 = total_balance  # Mortgages used to buy the home.
    line_3 = acquisition_cap
    line_4 = np.maximum(line_1, line_3)
    line_5 = line_1 + line_2
    line_6 = np.minimum(line_4, line_5)
    # Figure A note 3: acquisition debt above the limit can be home equity.
    line_7 = np.minimum(home_equity_cap, line_2 - line_6)
    line_8 = line_6 + line_7
    return line_8


@pytest.mark.parametrize("acquisition_cap,home_equity_cap,post_tcja_cap", CAPS)
@settings(max_examples=200)
@given(mortgages=MORTGAGES)
@example(mortgages=[(0, 0, 0, 0), (1_000_000, 100_000, 2015, 2020)])
def test_qualified_limit_and_deductible_share_stay_within_bounds(
    acquisition_cap, home_equity_cap, post_tcja_cap, mortgages
):
    first, second, _, _ = _mortgage_arrays(mortgages)
    total = first + second
    limit = _qualified_loan_limit(
        first, second, acquisition_cap, acquisition_cap, home_equity_cap
    )
    share = _deductible_share(total, limit)

    assert np.all(limit >= 0)
    assert np.all(limit <= total)
    assert np.all(share >= 0)
    assert np.all(share <= 1)
    assert np.all(share[total == 0] == 1)


@pytest.mark.parametrize("acquisition_cap,home_equity_cap,post_tcja_cap", CAPS)
@settings(max_examples=200)
@given(mortgages=MORTGAGES)
@example(
    mortgages=[
        (0, 0, 0, 0),
        (500_000, 50_000, 2015, 2020),
        (1_000_000, 100_000, 2020, 2015),
    ]
)
def test_pre_tcja_limit_matches_table_1_lines_3_through_8(
    acquisition_cap, home_equity_cap, post_tcja_cap, mortgages
):
    first, second, _, _ = _mortgage_arrays(mortgages)
    actual = _qualified_loan_limit(
        first, second, acquisition_cap, acquisition_cap, home_equity_cap
    )
    expected = _table_1_qualified_loan_limit(
        first + second, acquisition_cap, home_equity_cap
    )
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize("acquisition_cap,home_equity_cap,post_tcja_cap", CAPS)
@settings(max_examples=200)
@given(mortgages=MORTGAGES, interest=BALANCE)
@example(
    mortgages=[
        (900_000, 400_000, 2015, 2021),
        (400_000, 900_000, 2021, 2015),
        (0, 0, 0, 0),
    ],
    interest=65_000,
)
def test_pre_tcja_limit_and_share_never_fall_below_tcja(
    acquisition_cap, home_equity_cap, post_tcja_cap, mortgages, interest
):
    first, second, first_year, second_year = _mortgage_arrays(mortgages)
    total = first + second
    # Choose federal caps independently from each loan's vintage.
    first_cap = np.where(
        (first_year > 0) & (first_year <= 2017), acquisition_cap, post_tcja_cap
    )
    second_cap = np.where(
        (second_year > 0) & (second_year <= 2017), acquisition_cap, post_tcja_cap
    )
    tcja_limit = _qualified_loan_limit(first, second, first_cap, second_cap, 0)
    pre_tcja_limit = _qualified_loan_limit(
        first, second, acquisition_cap, acquisition_cap, home_equity_cap
    )
    assert np.all(pre_tcja_limit >= tcja_limit)
    pre_tcja_share = _deductible_share(total, pre_tcja_limit)
    tcja_share = _deductible_share(total, tcja_limit)
    assert np.all(pre_tcja_share >= tcja_share)
    assert np.all(interest * (pre_tcja_share - tcja_share) >= 0)


@pytest.mark.parametrize("acquisition_cap,home_equity_cap,post_tcja_cap", CAPS)
@settings(max_examples=200)
@given(mortgages=MORTGAGES, first_increase=BALANCE, second_increase=BALANCE)
@example(
    mortgages=[(0, 0, 0, 0), (1_000_000, 100_000, 2015, 2020)],
    first_increase=1,
    second_increase=0,
)
def test_pre_tcja_share_does_not_increase_as_balances_grow(
    acquisition_cap,
    home_equity_cap,
    post_tcja_cap,
    mortgages,
    first_increase,
    second_increase,
):
    first, second, _, _ = _mortgage_arrays(mortgages)
    total = first + second
    limit = _qualified_loan_limit(
        first, second, acquisition_cap, acquisition_cap, home_equity_cap
    )
    raised_first = first + first_increase
    raised_second = second + second_increase
    raised_total = raised_first + raised_second
    raised_limit = _qualified_loan_limit(
        raised_first,
        raised_second,
        acquisition_cap,
        acquisition_cap,
        home_equity_cap,
    )
    assert np.all(
        _deductible_share(raised_total, raised_limit) <= _deductible_share(total, limit)
    )


@pytest.mark.parametrize("acquisition_cap,home_equity_cap,post_tcja_cap", CAPS)
@settings(max_examples=200)
@given(mortgages=MORTGAGES)
def test_zero_home_equity_cap_preserves_the_existing_federal_balance_limit(
    acquisition_cap, home_equity_cap, post_tcja_cap, mortgages
):
    first, second, first_year, second_year = _mortgage_arrays(mortgages)
    first_cap = np.where(
        (first_year > 0) & (first_year <= 2017), acquisition_cap, post_tcja_cap
    )
    second_cap = np.where(
        (second_year > 0) & (second_year <= 2017), acquisition_cap, post_tcja_cap
    )
    actual = _qualified_loan_limit(first, second, first_cap, second_cap, 0)
    expected = np.minimum(
        first + second,
        _limited_mortgage_balance(first, second, first_cap, second_cap),
    )
    np.testing.assert_array_equal(actual, expected)
