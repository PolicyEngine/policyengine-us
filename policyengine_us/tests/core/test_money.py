"""Exercise NumPy storage and precision without constructing the US model."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location(
    "money", Path(__file__).parents[2] / "tools" / "money.py"
)
money = importlib.util.module_from_spec(spec)
spec.loader.exec_module(money)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_cent_neighbors(dtype):
    limit = np.array([100, 1_000, 10_000, 50_000], dtype=dtype)
    for offset in (-0.01, 0, 0.01):
        amount = (limit.astype(np.float64) + offset).astype(np.float32)
        assert np.all(money.at_most(amount, limit) == (offset <= 0))
        assert np.all(money.below(amount, limit) == (offset < 0))
        assert np.all(money.at_least(amount, limit) == (offset >= 0))
        assert np.all(money.above(amount, limit) == (offset > 0))


def test_monthly_income():
    assert money.at_most(np.float32(10_000.20) / np.float32(12), 833.35)
    assert money.at_least(np.float32(15_649.20) / np.float32(12), 1_304.10)
    parts = np.array([3_200, 200, 200], dtype=np.float32) / 12
    assert money.truncate_to_dollar(parts.sum()) == 300
    assert money.round_up_to_dollar(300.00003) == 300


def test_every_monthly_cent_through_5000():
    cents = np.arange(1, 500_001)
    monthly = ((cents * 12) / 100).astype(np.float32) / 12
    exact = cents / 100
    np.testing.assert_array_equal(money.to_cents(monthly), exact)
    for delta in (-1, 0, 1):
        limit = (cents + delta) / 100
        assert np.all(money.at_most(monthly, limit) == (delta >= 0))
        assert np.all(money.at_least(monthly, limit) == (delta <= 0))
        assert np.all(money.below(monthly, limit) == (delta > 0))
        assert np.all(money.above(monthly, limit) == (delta < 0))


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_rounding(dtype):
    values = np.array([-2.495, -1.005, 0, 1.004, 1.005, 2.495], dtype=dtype)
    original = values.copy()
    rounded = money.to_cents(values)
    assert rounded.dtype == np.float64
    np.testing.assert_array_equal(rounded, [-2.5, -1.01, 0, 1, 1.01, 2.5])
    np.testing.assert_array_equal(
        money.truncate_to_dollar(values), [-2, -1, 0, 1, 1, 2]
    )
    np.testing.assert_array_equal(
        money.round_up_to_dollar(values), [-2, -1, 0, 1, 2, 3]
    )
    np.testing.assert_array_equal(
        money.round_half_up_to_dollar(values), [-3, -1, 0, 1, 1, 3]
    )
    np.testing.assert_array_equal(values, original)


def test_round_down_to_cents():
    assert money.round_down_to_cents(57_065.736) == 57_065.73
    assert money.round_down_to_cents(50_541.99999999999) == 50_542
    limits = np.array([1.001, -1.001, 50_542.00000000001])
    np.testing.assert_array_equal(money.round_down_to_cents(limits), [1, -1.01, 50_542])


def test_round_up_to_cents():
    assert money.round_up_to_cents(57_065.736) == 57_065.74
    assert money.round_up_to_cents(50_542.00000000001) == 50_542
    limits = np.array([1.001, -1.001, 50_541.99999999999])
    np.testing.assert_array_equal(money.round_up_to_cents(limits), [1.01, -1, 50_542])


def test_margin_is_less_than_one_step():
    for limit in (33_100, 80_000, 139_244):
        assert money.at_most(np.float32(limit), limit)
        for cents in (1, 2, 3):
            over = np.float32(limit + cents / 100)
            under = np.float32(limit - cents / 100)
            assert money.above(over, limit) and not money.at_most(over, limit)
            assert money.below(under, limit) and not money.at_least(under, limit)
    # $300,000.01 is stored as $300,000.
    assert money.at_most(np.float32(300_000.01), 300_000)
    assert money.above(np.float32(300_000.02), 300_000)
    assert money.at_least(-0.005, 0)
    assert not money.above(0.005, 0)


def test_distinguishable_cents_at_high_asset_limit():
    # Both cents remain distinguishable after storage.
    assert money.to_cents(np.float32(130_000.01)) == 130_000.01
    assert money.to_cents(np.float32(130_000.02)) == 130_000.02


def test_nonfinite():
    assert money.below(0, np.inf)
    assert money.above(0, -np.inf)
    assert money.at_most(np.inf, np.inf)
    assert not money.at_least(0, np.inf)
    for compare in (money.at_most, money.at_least, money.below, money.above):
        assert not compare(np.nan, 0)
        assert not compare(0, np.nan)
    assert np.isnan(money.to_cents(np.nan))


@pytest.mark.parametrize("direction", [-1, 1])
def test_one_step_from_whole_dollar(direction):
    dollar = np.float32(40_000)
    amount = np.nextafter(dollar, dollar + np.float32(direction))
    assert money.to_cents(amount) == 40_000
    assert money.round_up_to_dollar(amount) == 40_000


def test_whole_dollar_sum():
    total = np.array([18_050.22, 16_443.91, 5_302.87], dtype=np.float32).sum()
    assert money.to_cents(total) == 39_797
    assert money.round_up_to_dollar(total) == 39_797


def test_every_stored_cent_through_70000():
    for start in range(0, 7_000_000, 100_000):
        exact = np.arange(start + 1, start + 100_001) / 100
        np.testing.assert_array_equal(money.to_cents(exact.astype(np.float32)), exact)


def test_float64_retains_distinguishable_cents():
    amounts = np.array([299_999.99, 300_000, 300_000.01], dtype=np.float64)
    for limit in (300_000, np.float64(300_000)):
        np.testing.assert_array_equal(
            money.at_most(amounts, limit), [True, True, False]
        )
        np.testing.assert_array_equal(
            money.at_least(amounts, limit), [False, True, True]
        )
        np.testing.assert_array_equal(money.below(amounts, limit), [True, False, False])
        np.testing.assert_array_equal(money.above(amounts, limit), [False, False, True])
    assert money.above(33_100.0078125, 33_100)


def test_float32_storage_margin_is_elementwise():
    stored = np.array([300_000.01, 33_100.01], dtype=np.float32)
    exact = np.array([300_000.01, 33_100], dtype=np.float64)
    np.testing.assert_array_equal(money.above(stored, exact), [False, True])
    np.testing.assert_array_equal(money.below(exact, stored), [False, True])
    np.testing.assert_array_equal(money.at_least(stored, exact), [True, True])
    np.testing.assert_array_equal(money.at_most(exact, stored), [True, True])


def test_directional_rounding_preserves_real_subcent_differences():
    assert money.round_down_to_cents(1.01 - 1e-9) == 1
    assert money.round_up_to_cents(1.01 + 1e-9) == 1.02
