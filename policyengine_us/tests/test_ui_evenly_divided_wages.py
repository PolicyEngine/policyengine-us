"""Rounding an equal share of a base period to cents, including ties."""

from itertools import product

import numpy as np
import pytest

from policyengine_us.variables.gov.states._ui_wage_records import (
    evenly_divided_wages,
    ui_wage_record_fits,
)


def rounded_shares(total, q):
    """Integer division with the half-cent ties rounded down and up."""
    whole, remainder = np.divmod(total, q)
    return whole + (2 * remainder > q), whole + (2 * remainder >= q)


@pytest.mark.parametrize("q", range(2, 9))
def test_rounding_each_share_and_the_pair(q):
    rng = np.random.default_rng(15449)
    total = np.r_[1:401, rng.choice(3_000_000, 2_000, replace=False) + 401]
    base = total / 100
    pairs = rounded_shares(2 * total, q)
    for high in rounded_shares(total, q):
        h = high / 100
        for second, count, pair in product(
            (None, h), (None, q), (None, 2 * h, pairs[0] / 100, pairs[1] / 100)
        ):
            actual = evenly_divided_wages(base, h, second, pair, count, q)
            np.testing.assert_array_equal(actual, high > 0)

        # The general check can also admit uneven quarters. Test the exception
        # alone on both sides, fixing the count to rule out a different split.
        for sign in (-1, 1):
            outside = (q * high + sign * (q // 2 + 1)) / 100
            assert not evenly_divided_wages(outside, h, h, 2 * h, q, q).any()
        # Enumerate all nearby pair totals. Beyond two cents from twice the
        # rounded quarter neither way of rounding the pair can reach them.
        for offset in range(-2, 3):
            c = 2 * high + offset
            possible = (high > 0) & (
                (offset == 0)
                | (c == pairs[0])
                | (c == pairs[1])
                | ((q == 2) & (c == high))
            )
            actual = evenly_divided_wages(base, h, h, c / 100, q, q)
            np.testing.assert_array_equal(actual, possible)

        # The public check only takes S and C in a four-quarter base period.
        n = max(4, q)
        for count in (None, q):
            actual = ui_wage_record_fits(
                base, h, quarters_with_wages=count, max_base_period_quarters=n
            )
            np.testing.assert_array_equal(actual, high > 0)


def test_two_quarters_that_are_not_neighbors():
    # The highest two consecutive quarters then hold one paid quarter.
    for total, fits in ((5_000.01, True), (4_999.99, True), (5_000.02, False)):
        record = (total, 2_500, 2_500, 2_500)
        assert bool(ui_wage_record_fits(*record)) == fits
        assert bool(ui_wage_record_fits(*record, 2)) == fits
    # Of three or four paid quarters, two are always neighbors.
    assert not ui_wage_record_fits(7_500.01, 2_500, 2_500, 2_500)
    assert not ui_wage_record_fits(2_500.01, 625, 625, 625)


def test_invalid_entries_cannot_use_the_exception():
    for position, bad in product(range(5), (np.nan, np.inf, -np.inf, -0.01)):
        record = [2_500.01, 625, 625, 1_250, 4]
        record[position] = bad
        assert not ui_wage_record_fits(*record)
    for count in (0, 1, 3, 3.5, 5):
        assert not ui_wage_record_fits(2_500.01, 625, 625, 1_250, count)
    # Oklahoma's alternative test needs only a positive taxable total, but
    # even one taxable cent needs a taxable high quarter of its own.
    assert not evenly_divided_wages(0.01, 0)


def test_whole_cents_have_no_extra_storage_allowance():
    assert not ui_wage_record_fits(
        57_345.65, 8_192.23, quarters_with_wages=7, max_base_period_quarters=8
    )
    assert not ui_wage_record_fits(
        65_536.05, 8_192, quarters_with_wages=8, max_base_period_quarters=8
    )
    assert not ui_wage_record_fits(2_500, 625, 625, 1_250.01)


@pytest.mark.parametrize("factor", [1.03, 1.5, 2.0])
def test_grown_shares(factor):
    # A one-cent difference grows to at most two, even at a whole-cent landing.
    record = np.float32([100.05, 25.01, 25.01, 50.02]) * factor
    assert ui_wage_record_fits(*record, 4)
    # At the two-cent boundary, growth by two hides the fraction completely.
    record = np.float32([100.06, 25.01, 25.01, 50.03]) * factor
    assert bool(ui_wage_record_fits(*record, 4)) == (factor < 2)


@pytest.mark.parametrize(
    "record",
    [
        (99.99, 100),
        (400.01, 100, 99),
        (250, 100, 100.01),
        (179.99, 100, 80),
        (340.01, 100, 80),
        (180, 100, 80, 99.99),
        (250, 100, 80, 180.01),
        (250, 100, None, 200.01),
        (150, 100, None, 150.01),
        (240.01, 100, None, 120),
        (200.01, 100, 99, None, 2),
        (100.01, 100, 0.01, None, 3),
    ],
)
def test_uneven_quarters_get_no_extra_cent(record):
    assert not ui_wage_record_fits(*record)
