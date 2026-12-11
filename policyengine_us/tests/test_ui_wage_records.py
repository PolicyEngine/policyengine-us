"""Tests of the shared state UI wage-record consistency check.

Real records come from four quarters of whole-cent wages, stored as float32
the way PolicyEngine Core stores float inputs. Every real record must fit,
with any combination of the optional inputs. Impossible records one cent
outside an identity must fail below $131,072, where float32 holds every cent.
"""

import itertools

import numpy as np
import pytest

from policyengine_us.variables.gov.states._ui_wage_records import (
    reading_error_cents,
    ui_wage_record_fits,
)

# Whole-cent quarter amounts: zero, small, either side of the float32 cent
# limit ($131,072), and large amounts with cents.
QUARTER_CENTS = [
    0,
    1,
    99,
    100_00,
    1_234_56,
    41_666_67,
    65_535_99,
    65_536_01,
    131_071_99,
    131_072_00,
    131_072_01,
    166_666_68,
    262_144_03,
    999_999_99,
    1_048_576_07,
]
OPTIONAL = ("second", "consecutive", "quarters")


def stored(cents):
    """Dollar amounts as PolicyEngine Core stores them."""
    return np.float32(np.asarray(cents, dtype=np.float64) / 100)


def record(quarters):
    """(B, H, S, C, Q) in cents for quarters q1..q4 in calendar order."""
    ranked = sorted(quarters, reverse=True)
    consecutive = max(quarters[i] + quarters[i + 1] for i in range(3))
    return (
        sum(quarters),
        ranked[0],
        ranked[1],
        consecutive,
        sum(q > 0 for q in quarters),
    )


def real_records():
    rng = np.random.default_rng(20261211)
    records = []
    # Every positive record of four quarters drawn from a small value set,
    # including ties and empty quarters.
    small = [0, 1, 99, 41_666_67, 131_072_01, 166_666_68]
    for quarters in itertools.product(small, repeat=4):
        if any(quarters):
            records.append(record(quarters))
    # Random records from the full value set and from uniform cents.
    for _ in range(4_000):
        quarters = [int(rng.choice(QUARTER_CENTS)) for _ in range(4)]
        if any(quarters):
            records.append(record(quarters))
    for scale in (10_000_00, 200_000_00, 2_000_000_00):
        for _ in range(4_000):
            quarters = [int(x) for x in rng.integers(0, scale, 4)]
            quarters[int(rng.integers(0, 4))] = max(quarters) or 1
            records.append(record(quarters))
    return np.array(records, dtype=np.int64)


REAL = real_records()


def fits(b, h, s=None, c=None, q=None):
    return ui_wage_record_fits(
        stored(b),
        stored(h),
        None if s is None else stored(s),
        None if c is None else stored(c),
        None if q is None else np.asarray(q, dtype=np.int32),
    )


@pytest.mark.parametrize(
    "supplied",
    [
        combination
        for size in range(len(OPTIONAL) + 1)
        for combination in itertools.combinations(OPTIONAL, size)
    ],
    ids=lambda supplied: "+".join(supplied) or "base_and_high",
)
def test_every_real_record_fits(supplied):
    b, h, s, c, q = REAL.T
    result = fits(
        b,
        h,
        s if "second" in supplied else None,
        c if "consecutive" in supplied else None,
        q if "quarters" in supplied else None,
    )
    rejected = REAL[~result]
    assert not len(rejected), (
        f"Real records rejected (cents B, H, S, C, Q): {rejected[:5]}"
    )


def test_reading_error_is_zero_below_the_float32_cent_limit():
    assert reading_error_cents(stored([0, 1, 13_107_199])).tolist() == [0, 0, 0]
    assert reading_error_cents(
        stored([13_107_200, 26_214_400, 52_428_800])
    ).tolist() == [1, 2, 3]
    assert reading_error_cents(stored(104_857_600)).tolist() == 6


def test_high_earner_with_equal_quarters_fits():
    # Four quarters of $41,666.67 make $166,666.68, which float32 stores as
    # $166,666.6875. Read as 16,666,669 cents, it exceeds 4 x 4,166,667 by one
    # cent, which the one-cent reading error above $131,072 allows.
    assert fits([16_666_668], [4_166_667], q=[4]).tolist() == [True]
    assert fits([16_666_668], [4_166_667], [4_166_667], [8_333_334], [4]).tolist() == [
        True
    ]


# Impossible records one cent outside each identity, beside the record on its
# boundary, all below $131,072. Amounts in cents: (B, H, S, C, Q).
BOUNDARIES = {
    "high quarter positive": ((4, 1, None, None, None), (4, 0, None, None, None)),
    "high quarter at most base": (
        (5_000_00, 5_000_00, None, None, None),
        (4_999_99, 5_000_00, None, None, None),
    ),
    "base at most four high quarters": (
        (20_000_00, 5_000_00, None, None, None),
        (20_000_01, 5_000_00, None, None, None),
    ),
    "second quarter at most high": (
        (10_000_00, 5_000_00, 5_000_00, None, None),
        (10_000_01, 5_000_00, 5_000_01, None, None),
    ),
    "two highest at most base": (
        (8_000_00, 5_000_00, 3_000_00, None, None),
        (7_999_99, 5_000_00, 3_000_00, None, None),
    ),
    "base at most high plus three seconds": (
        (14_000_00, 5_000_00, 3_000_00, None, None),
        (14_000_01, 5_000_00, 3_000_00, None, None),
    ),
    "consecutive at least high": (
        (9_000_00, 5_000_00, None, 5_000_00, None),
        (9_000_00, 5_000_00, None, 4_999_99, None),
    ),
    "consecutive at most two highest": (
        (9_000_00, 5_000_00, 3_000_00, 8_000_00, None),
        (9_000_00, 5_000_00, 3_000_00, 8_000_01, None),
    ),
    "consecutive at most twice high": (
        (10_000_00, 5_000_00, None, 10_000_00, None),
        (10_000_01, 5_000_00, None, 10_000_01, None),
    ),
    "consecutive at most base": (
        (6_000_00, 5_000_00, None, 6_000_00, None),
        (6_000_00, 5_000_00, None, 6_000_01, None),
    ),
    "base at most two consecutives": (
        (12_000_00, 5_000_00, None, 6_000_00, None),
        (12_000_01, 5_000_00, None, 6_000_00, None),
    ),
    "base at most quarters times high": (
        (10_000_00, 5_000_00, None, None, 2),
        (10_000_01, 5_000_00, None, None, 2),
    ),
    "one quarter means base equals high": (
        (5_000_00, 5_000_00, None, None, 1),
        (5_000_01, 5_000_00, None, None, 1),
    ),
    "at most four quarters": (
        (20_000_00, 5_000_00, None, None, 4),
        (20_000_00, 5_000_00, None, None, 5),
    ),
}


def one(values):
    return [None if v is None else [v] for v in values]


@pytest.mark.parametrize("identity", BOUNDARIES)
def test_one_cent_outside_each_identity_fails(identity):
    on_boundary, outside = BOUNDARIES[identity]
    assert fits(*one(on_boundary)).tolist() == [True], on_boundary
    assert fits(*one(outside)).tolist() == [False], outside


def test_zero_or_missing_optional_inputs_add_no_identity():
    # A zero second quarter, consecutive pair or quarter count is read as not
    # supplied, so these records are checked on B and H alone.
    assert fits([20_000_00], [5_000_00], [0], [0], [0]).tolist() == [True]


@pytest.mark.parametrize(
    "values",
    [
        (5_000_00, 5_000_00, -1, None, None),
        (5_000_00, 5_000_00, None, -1, None),
        (5_000_00, 5_000_00, None, None, -1),
        (-1, 0, None, None, None),
    ],
)
def test_negative_inputs_fail(values):
    assert fits(*one(values)).tolist() == [False]


def test_zero_quarters_with_positive_base_period_wages_fail():
    # The invariant tests' contradictory record: every quarter input zero and
    # base-period wages positive, whatever the quarter count.
    for q in (None, 0, 2, 4):
        assert fits(
            [100_000_00], [0], [0], [0], None if q is None else [q]
        ).tolist() == [False]


def test_no_wages_fail():
    # H > 0 is its own identity: with B = H = 0 the other identities hold.
    assert fits([0], [0]).tolist() == [False]
    assert fits([0], [0], [0], [0], [0]).tolist() == [False]


def test_each_person_is_checked_on_their_own_inputs():
    # One person supplies only B and H, another all inputs.
    result = fits(
        [20_000_00, 14_000_01],
        [5_000_00, 5_000_00],
        [0, 3_000_00],
        [0, 8_000_00],
        [0, 4],
    )
    assert result.tolist() == [True, False]
