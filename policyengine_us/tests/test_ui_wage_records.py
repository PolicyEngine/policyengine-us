"""Tests of the shared state UI wage-record consistency check.

Real records come from four quarters of whole-cent wages (and, for the
max_base_period_quarters tests, one to eight quarters), stored as float32 the
way PolicyEngine Core stores float inputs. Every real record with wages
must fit, with any combination of the optional inputs, and also after its amounts
grow with incomes. A record that breaks an identity between two inputs by a cent
must fail below $131,072, where rounding the stored value recovers every cent. One
that breaks a sum or a multiple must fail once three roundings of each amount
can't explain it. With small wages, that is by a cent.
"""

import itertools
import warnings
from fractions import Fraction

import numpy as np
import pytest

from policyengine_us.variables.gov.states._ui_wage_records import (
    nearest_cents,
    reaches_multiple,
    reading_error_cents,
    ui_wage_record_fits,
    whole_cents,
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
    10_000_000_01,
    999_999_999_99,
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
    for scale in (10_000_00, 200_000_00, 2_000_000_00, 1_000_000_000_00):
        for _ in range(4_000):
            quarters = [int(x) for x in rng.integers(0, scale, 4)]
            quarters[int(rng.integers(0, 4))] = max(quarters) or 1
            records.append(record(quarters))
    return np.array(records, dtype=np.int64)


REAL = real_records()


def fits(b, h, s=None, c=None, q=None, n=4, short=False):
    return ui_wage_record_fits(
        stored(b),
        stored(h),
        None if s is None else stored(s),
        None if c is None else stored(c),
        None if q is None else np.asarray(q, dtype=np.int32),
        max_base_period_quarters=n,
        base_period_wages_can_fall_short=short,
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


def test_every_real_record_fits_when_base_period_wages_can_fall_short():
    # The option only drops identities, so every real record still fits.
    assert fits(*REAL.T, short=True).all()


def long_records(length, count):
    """(B, H, Q) in cents for records of `length` quarters of whole cents."""
    rng = np.random.default_rng(length)
    rows = []
    for _ in range(count):
        wages = [int(rng.choice(QUARTER_CENTS)) for _ in range(length)]
        wages[0] = wages[0] or 1
        rows.append(wages)
    for _ in range(count):
        wages = [int(x) for x in rng.integers(0, 2_000_000_00, length)]
        wages[int(rng.integers(0, length))] = max(wages) or 1
        rows.append(wages)
    rows.append([41_666_67] * length)
    return np.array(
        [(sum(w), max(w), sum(x > 0 for x in w)) for w in rows], dtype=np.int64
    )


@pytest.mark.parametrize("length", range(1, 9))
def test_extended_base_period_records_fit(length):
    # A state that extends the base period by up to four quarters passes 8.
    b, h, q = long_records(length, 1_000).T
    assert fits(b, h, n=8).all()
    assert fits(b, h, q=q, n=8).all()


def test_extended_base_period_bounds():
    # B <= 8H and Q <= 8 with eight quarters; four is the default. Rounding an even
    # split to the cent can add half a cent a quarter.
    assert fits([800_000, 800_004], [100_000] * 2, n=8).tolist() == [True, True]
    assert fits([800_005], [100_000], n=8).tolist() == [False]
    assert fits([800_000], [100_000], q=[8], n=8).tolist() == [True]
    assert fits([100_000], [100_000], q=[9], n=8).tolist() == [False]
    assert fits([500_002, 500_003], [100_000] * 2, q=[5, 5], n=8).tolist() == [
        True,
        False,
    ]
    assert fits([100_001], [100_000], q=[1], n=8).tolist() == [False]
    # Eight quarters with wages need seven cents beyond the high quarter.
    assert fits([100_007], [100_000], q=[8], n=8).tolist() == [True]
    assert fits([100_006], [100_000], q=[8], n=8).tolist() == [False]
    assert fits([500_000], [100_000]).tolist() == [False]
    assert fits([500_000], [100_000], q=[5]).tolist() == [False]
    assert fits([500_000], [100_000], q=[5], n=5).tolist() == [True]
    assert fits([500_000], [100_000], n=np.int64(5)).tolist() == [True]
    # Above $131,072 the bound allows for rounding: eight quarters of
    # $41,666.67 make $333,333.36, and 12 more cents are within what rounding can
    # explain.
    assert fits([33_333_336], [4_166_667], q=[8], n=8).tolist() == [True]
    assert fits([33_333_348], [4_166_667], n=8).tolist() == [True]
    assert fits([33_333_349], [4_166_667], n=8).tolist() == [False]


def test_default_is_four_quarters():
    # Called without the argument and with 4, at the bound and a cent above what
    # rounding an even split explains.
    b = stored([400_000, 400_003, 500_000])
    h = stored([100_000, 100_000, 100_000])
    q = np.int32([4, 4, 5])
    for count in (None, q):
        default = ui_wage_record_fits(b, h, quarters_with_wages=count)
        assert default.tolist() == [True, False, False]
        explicit = ui_wage_record_fits(
            b, h, quarters_with_wages=count, max_base_period_quarters=4
        )
        assert explicit.tolist() == default.tolist()


@pytest.mark.parametrize("n", [1, 2, 3, 12, 64])
def test_other_limits(n):
    # Quarters of $100, so that every total is far below $32,768.
    assert fits([n * 10_000], [10_000], n=n).tolist() == [True]
    # Rounding an even split explains half a cent a quarter, and nothing for one.
    most = n * 10_000 + n // 2
    assert fits([most, most + 1], [10_000] * 2, n=n).tolist() == [True, False]
    assert fits([n * 10_000], [10_000], q=[n], n=n).tolist() == [True]
    assert fits([10_000], [10_000], q=[n + 1], n=n).tolist() == [False]


def test_exact_checks_and_rounding_with_eight_quarters():
    # H <= B and Q = 1 stay exact above $131,072.
    assert fits([13_107_202], [13_107_203], n=8).tolist() == [False]
    assert fits([13_107_203], [13_107_202], q=[1], n=8).tolist() == [False]
    assert fits([13_107_202], [13_107_202], q=[1], n=8).tolist() == [True]
    # Five quarters of $131,072.24 make $655,361.20. Three roundings of B and of
    # each of the five H explain 20 cents more, and not 21 (the coefficient follows
    # Q and n, not four).
    for limit in (dict(q=[5, 5], n=8), dict(n=5)):
        assert fits([65_536_140, 65_536_141], [13_107_224] * 2, **limit).tolist() == [
            True,
            False,
        ]


@pytest.mark.parametrize(
    "n", [np.int8(8), np.int32(8), np.uint8(8), np.uint64(8)], ids=str
)
def test_numpy_integer_limits(n):
    assert fits([800_000], [100_000], q=[8], n=n).tolist() == [True]


@pytest.mark.parametrize(
    "inputs",
    [dict(s=[50_000]), dict(c=[100_000]), dict(s=[50_000], c=[100_000])],
    ids=["second", "consecutive", "both"],
)
def test_second_and_consecutive_quarters_need_four_quarters(inputs):
    with pytest.raises(ValueError):
        fits([150_000], [100_000], n=8, **inputs)


@pytest.mark.parametrize("n", [3, 5])
def test_second_and_consecutive_quarters_need_exactly_four(n):
    with pytest.raises(ValueError):
        fits([150_000], [100_000], s=[50_000], n=n)


@pytest.mark.parametrize("n", [0, -4, 65, 2**53])
def test_base_period_needs_a_quarter(n):
    with pytest.raises(ValueError):
        fits([100_000], [100_000], n=n)


@pytest.mark.parametrize(
    "n",
    [4.0, 4.5, True, np.True_, "4", None, np.array(4), np.timedelta64(4, "ns")],
    ids=repr,
)
def test_base_period_length_is_a_whole_number(n):
    with pytest.raises(TypeError):
        fits([100_000], [100_000], n=n)


def test_reading_error_is_zero_below_the_float32_cent_limit():
    assert reading_error_cents(stored([0, 1, 13_107_199])).tolist() == [0, 0, 0]
    assert reading_error_cents(
        stored([13_107_200, 26_214_400, 52_428_800])
    ).tolist() == [1, 2, 3]
    assert reading_error_cents(stored(104_857_600)).tolist() == 6


def test_reading_error_at_the_float32_extremes_raises_no_warning():
    # np.spacing underflows at zero and overflows at the largest float32.
    top = np.finfo(np.float32).max
    with warnings.catch_warnings(), np.errstate(all="raise"):
        warnings.simplefilter("error")
        assert reading_error_cents(np.float32(0)).tolist() == 0
        assert reading_error_cents(top).tolist() == 50 * 2**104
        assert reading_error_cents(np.array([0, top], dtype=np.float32)).tolist() == [
            0,
            50 * 2**104,
        ]


def test_high_earner_with_equal_quarters_fits():
    # Four quarters of $41,666.67 make $166,666.68, which float32 stores as
    # $166,666.6875. To the nearest cent that is a cent more than 4 x $41,666.67. The
    # stored amounts are exactly 4 to 1.
    assert fits([16_666_668], [4_166_667], q=[4]).tolist() == [True]
    assert fits([16_666_668], [4_166_667], [4_166_667], [8_333_334], [4]).tolist() == [
        True
    ]


def test_how_far_high_wages_can_miss_a_sum_or_multiple():
    # The most cents over each identity that three roundings of every amount can
    # explain, and one cent more.
    # B over 4 x $41,666.67. The four roundings of H weigh as much as B's.
    assert fits([16_666_674, 16_666_675], [4_166_667] * 2).tolist() == [True, False]
    # B over 2 x $83,333.34, with two quarters.
    assert fits([16_666_674, 16_666_675], [8_333_334] * 2, q=[2, 2]).tolist() == [
        True,
        False,
    ]
    # C over H + S, both $83,333.34. B equals C.
    assert fits(
        [16_666_674, 16_666_675],
        [8_333_334] * 2,
        [8_333_334] * 2,
        [16_666_674, 16_666_675],
    ).tolist() == [True, False]
    # B over $250,000 + 3 x $131,072.12.
    assert fits(
        [64_321_659, 64_321_660], [25_000_000] * 2, [13_107_212] * 2
    ).tolist() == [True, False]
    # B over 2 x C = 2 x $83,333.34.
    assert fits(
        [16_666_674, 16_666_675], [5_000_000] * 2, c=[8_333_334] * 2
    ).tolist() == [True, False]
    # B under H + S = 2 x $83,333.34.
    assert fits(
        [16_666_664, 16_666_663], [8_333_334] * 2, [8_333_334] * 2
    ).tolist() == [True, False]


def test_a_cent_too_much_can_pass_with_higher_wages():
    # Equal quarters: here the cents come from rounding an even split, two for four
    # quarters and three for seven. Four quarters of $8,191.75 make $32,767, and of
    # $8,192 make $32,768.
    assert fits([3_276_702, 3_276_703], [819_175] * 2).tolist() == [True, False]
    assert fits([3_276_802, 3_276_803], [819_200] * 2).tolist() == [True, False]
    # Seven quarters of $4,096.24 make $28,673.68.
    assert fits([2_867_371, 2_867_372], [409_624] * 2, q=[7, 7], n=8).tolist() == [
        True,
        False,
    ]
    # Uneven quarters: the cent comes from storage. $16,384.05 and three quarters of
    # $4,096.16 make $28,672.53.
    assert fits([2_867_254, 2_867_255], [1_638_405] * 2, [409_616] * 2).tolist() == [
        True,
        False,
    ]
    # C over 2 x H = 2 x $20,000, without S. B equals C.
    assert fits(
        [4_000_001, 4_000_002], [2_000_000] * 2, c=[4_000_001, 4_000_002]
    ).tolist() == [True, False]


def test_two_input_identities_are_exact_at_high_wages():
    # Reading keeps order and equality. $131,072.03 reads 13,107,203 cents
    # and $131,072.02 reads 13,107,202, so a high quarter one cent above
    # base-period wages fails although both have a one-cent reading error.
    assert fits([13_107_202], [13_107_203]).tolist() == [False]
    # Wages in one quarter (S = 0 or Q = 1) need B = H exactly.
    assert fits([13_107_202], [13_107_200], s=[0]).tolist() == [False]
    assert fits([13_107_202], [13_107_200], q=[1]).tolist() == [False]
    assert fits([13_107_202], [13_107_202], [0], [13_107_202], [1]).tolist() == [True]
    # So does a one-quarter base period with no quarter count passed:
    # $150,000.01 reads two cents above $150,000.00, within B <= nH's
    # allowance.
    assert fits([15_000_001], [15_000_000], n=1).tolist() == [False]
    assert fits([15_000_000], [15_000_000], n=1).tolist() == [True]
    # S one cent above H ($131,072.03 against $131,072.02), with B = H + S.
    assert fits([26_214_405], [13_107_202], [13_107_203]).tolist() == [False]
    # C one cent above B, with B = H.
    assert fits([13_107_202], [13_107_202], c=[13_107_203]).tolist() == [False]
    # H one cent above C ($131,072.03 against $131,072.02).
    assert fits([20_000_000], [13_107_203], c=[13_107_202]).tolist() == [False]


def test_second_quarter_links_to_the_consecutive_pair_and_the_count():
    # S = 0 means wages in one quarter, so C = H exactly, even where B can
    # fall short and C <= B is dropped. $131,072.00 reads a cent above
    # $131,071.99, within C <= H + S's allowance.
    assert fits([13_107_199], [13_107_199], [0], [13_107_200], short=True).tolist() == [
        False
    ]
    assert fits([13_107_199], [13_107_199], [0], [13_107_199], short=True).tolist() == [
        True
    ]
    # S = 0 also means Q <= 1. At $131,072.02, the reading allowance on
    # B >= H + a cent would otherwise admit Q = 2 in the default mode.
    assert fits([13_107_202], [13_107_202], [0], q=[2]).tolist() == [False]
    assert fits([13_107_202], [13_107_202], [0], q=[2], short=True).tolist() == [False]
    assert fits([10_000_00], [10_000_00], [0], q=[1], short=True).tolist() == [True]
    # Q = 1 means S = 0. One cent of S passes H + S <= B's allowance at
    # $131,072.02, but it is a second quarter with wages.
    assert fits([13_107_202], [13_107_202], [1], q=[1]).tolist() == [False]
    assert fits([13_107_202], [13_107_202], [0], q=[1]).tolist() == [True]
    # A count of the quarters that hold B's wages can leave S's quarter out.
    assert fits([13_107_202], [13_107_202], [1], q=[1], short=True).tolist() == [True]


# Impossible records one cent outside each identity, beside the record on its
# boundary, all below $131,072. Where the record can be an even split, the boundary
# includes the cents that rounding it explains. Amounts in cents: (B, H, S, C, Q).
BOUNDARIES = {
    "high quarter positive": ((4, 1, None, None, None), (4, 0, None, None, None)),
    "high quarter at most base": (
        (5_000_00, 5_000_00, None, None, None),
        (4_999_99, 5_000_00, None, None, None),
    ),
    "base at most four high quarters": (
        (20_000_02, 5_000_00, None, None, None),
        (20_000_03, 5_000_00, None, None, None),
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
        (10_000_01, 5_000_00, None, 10_000_01, None),
        (10_000_02, 5_000_00, None, 10_000_02, None),
    ),
    "consecutive at most twice high, in an uneven record": (
        (12_000_00, 5_000_00, None, 10_000_00, None),
        (12_000_00, 5_000_00, None, 10_000_01, None),
    ),
    "consecutive at most base": (
        (6_000_00, 5_000_00, None, 6_000_00, None),
        (6_000_00, 5_000_00, None, 6_000_01, None),
    ),
    "base at most two consecutives": (
        (12_000_00, 5_000_00, None, 6_000_00, None),
        (12_000_01, 5_000_00, None, 6_000_00, None),
    ),
    "one quarter means base equals high": (
        (5_000_00, 5_000_00, None, None, 1),
        (5_000_01, 5_000_00, None, None, 1),
    ),
    "base at most two quarters times high": (
        (10_000_01, 5_000_00, None, None, 2),
        (10_000_02, 5_000_00, None, None, 2),
    ),
    "base at most three quarters times high": (
        (15_000_01, 5_000_00, None, None, 3),
        (15_000_02, 5_000_00, None, None, 3),
    ),
    "a zero second quarter means base equals high": (
        (5_000_00, 5_000_00, 0, None, None),
        (5_000_01, 5_000_00, 0, None, None),
    ),
    "at most four quarters": (
        (20_000_00, 5_000_00, None, None, 4),
        (20_000_00, 5_000_00, None, None, 5),
    ),
    "a second quarter with wages adds a cent": (
        (5_000_01, 5_000_00, None, None, 2),
        (5_000_00, 5_000_00, None, None, 2),
    ),
    "three quarters with wages add two cents": (
        (5_000_02, 5_000_00, None, None, 3),
        (5_000_01, 5_000_00, None, None, 3),
    ),
    "four quarters with wages add three cents": (
        (5_000_03, 5_000_00, None, None, 4),
        (5_000_02, 5_000_00, None, None, 4),
    ),
}


def one(values):
    return [None if v is None else [v] for v in values]


@pytest.mark.parametrize("identity", BOUNDARIES)
def test_one_cent_outside_each_identity_fails(identity):
    on_boundary, outside = BOUNDARIES[identity]
    assert fits(*one(on_boundary)).tolist() == [True], on_boundary
    assert fits(*one(outside)).tolist() == [False], outside


def test_missing_optional_inputs_add_no_identity():
    # An input left out adds no identity, so this record is checked on B and
    # H alone.
    assert fits([20_000_00], [5_000_00]).tolist() == [True]


@pytest.mark.parametrize(
    "values",
    [
        # Base-period wages above the high quarter need a second quarter, a
        # consecutive pair and a quarter count above zero.
        (12_000_00, 8_000_00, 0, None, None),
        (5_000_00, 5_000_00, None, 0, None),
        (5_000_00, 5_000_00, None, None, 0),
    ],
)
def test_passed_zero_is_a_real_zero(values):
    assert fits(*one(values)).tolist() == [False]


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


def test_fractions_below_a_cent_and_of_a_quarter_fail():
    dollars = np.float32([100])
    # A negative second quarter that rounds to zero cents is still negative.
    assert ui_wage_record_fits(dollars, dollars, np.float32([-0.004])).tolist() == [
        False
    ]
    for count in (-0.5, 0.5, 2.5):
        assert ui_wage_record_fits(
            dollars, dollars, quarters_with_wages=np.float64([count])
        ).tolist() == [False]


INPUT_NAMES = (
    "base_period_wages",
    "high_quarter_wages",
    "second_high_quarter_wages",
    "highest_two_consecutive_quarter_wages",
    "quarters_with_wages",
)
# Wages in two quarters, and wages in one quarter (where S = 0).
VALID_RECORDS = [
    dict(zip(INPUT_NAMES, (10_000.0, 5_000.0, 5_000.0, 10_000.0, 2))),
    dict(zip(INPUT_NAMES, (5_000.0, 5_000.0, 0.0, 5_000.0, 1))),
]


# A signalling NaN, which warns when widened to float64 unless masked first.
SIGNALLING_NAN = np.array([0x7F800001], dtype=np.uint32).view(np.float32)


@pytest.mark.parametrize("name", INPUT_NAMES)
@pytest.mark.parametrize(
    "value",
    [np.float32(np.nan), np.float32(np.inf), np.float32(-np.inf), SIGNALLING_NAN[0]],
    ids=["nan", "inf", "-inf", "signalling_nan"],
)
@pytest.mark.parametrize("record", VALID_RECORDS, ids=["two_quarters", "one_quarter"])
def test_non_finite_inputs_fail_without_warnings(name, value, record):
    inputs = {k: np.asarray([v], dtype=np.float32) for k, v in record.items()}
    assert ui_wage_record_fits(**inputs).tolist() == [True]
    inputs[name] = np.full(1, value, dtype=np.float32)
    with warnings.catch_warnings(), np.errstate(all="raise"):
        warnings.simplefilter("error")
        assert ui_wage_record_fits(**inputs).tolist() == [False]


@pytest.mark.parametrize("name", INPUT_NAMES[:4])
@pytest.mark.parametrize("record", VALID_RECORDS, ids=["two_quarters", "one_quarter"])
def test_amounts_beyond_float32_fail_without_warnings(name, record):
    # A float64 amount above float32's range overflows to infinity when read.
    inputs = {k: np.asarray([v], dtype=np.float64) for k, v in record.items()}
    inputs[name] = np.float64([1e39])
    with warnings.catch_warnings(), np.errstate(all="raise"):
        warnings.simplefilter("error")
        assert ui_wage_record_fits(**inputs).tolist() == [False]
        assert nearest_cents(np.float64([1e39])).tolist() == [0]
        assert reading_error_cents(np.float64([1e39])).tolist() == [0]


def test_huge_records_fit_without_overflow():
    # Four quarters of 2**78 dollars, and four of a quarter of float32's
    # largest finite value, are real records whose error budgets pass int64.
    for quarter in (np.float32(2.0**78), np.finfo(np.float32).max / 4):
        quarter = np.float32(quarter)
        with warnings.catch_warnings(), np.errstate(all="raise"):
            warnings.simplefilter("error")
            result = ui_wage_record_fits(
                np.float32([4 * np.float64(quarter)]),
                np.float32([quarter]),
                np.float32([quarter]),
                np.float32([2 * np.float64(quarter)]),
                np.int32([4]),
            )
        assert result.tolist() == [True]


def test_scalar_and_empty_inputs():
    with warnings.catch_warnings(), np.errstate(all="raise"):
        warnings.simplefilter("error")
        scalar = ui_wage_record_fits(100.0, 100.0, 0.0, 100.0, 1)
        empty = ui_wage_record_fits(
            np.zeros(0, np.float32),
            np.zeros(0, np.float32),
            np.zeros(0, np.float32),
            np.zeros(0, np.float32),
            np.zeros(0, np.int32),
        )
    assert scalar.shape == () and bool(scalar)
    assert not bool(ui_wage_record_fits(400.03, 100.0))
    assert empty.shape == (0,) and empty.dtype == bool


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


def test_quarters_with_wages_lower_bound_allows_for_rounding():
    # H + (Q - 1) cents <= B allows for three roundings of B and H, 4.69 cents in
    # all at $150,000. So B = H fits with up to five quarters.
    assert fits([15_000_001], [15_000_000], q=[2]).tolist() == [True]
    assert fits([15_000_000], [15_000_000], q=[4]).tolist() == [True]
    assert fits([15_000_000] * 2, [15_000_000] * 2, q=[5, 6], n=8).tolist() == [
        True,
        False,
    ]
    # A real collision the allowance must cover: $299,999.99 and two one-cent
    # quarters make $300,000.01, and float32 stores both as $300,000.00.
    assert stored([29_999_999]) == stored([30_000_001])
    assert fits([30_000_001], [29_999_999], q=[3]).tolist() == [True]
    # Eight quarters: $131,072.07 and seven one-cent quarters.
    assert fits([13_107_214], [13_107_207], q=[8], n=8).tolist() == [True]


def test_base_period_wage_shortfall_preserves_remaining_bounds():
    # A Texas repeat claimant: $24,000 of benefit wage credits in three
    # quarters, under a $30,000 high quarter whose wages qualified a claim.
    assert fits([24_000_00], [30_000_00], q=[3]).tolist() == [False]
    assert fits([24_000_00], [30_000_00], q=[3], short=True).tolist() == [True]
    # Every wage reused: no credits and no credited quarters.
    assert fits([0], [30_000_00], q=[0], short=True).tolist() == [True]
    # B <= nH, B <= Q x H and Q = 1 (B <= H) still bind, past the cents that rounding
    # an even split explains: two for four quarters, one for two.
    assert fits([12_000_03], [3_000_00], short=True).tolist() == [False]
    assert fits([6_000_02], [3_000_00], q=[2], short=True).tolist() == [False]
    assert fits([3_000_01], [3_000_00], q=[1], short=True).tolist() == [False]
    assert fits([3_000_00], [3_000_00], q=[5], short=True).tolist() == [False]
    # So do B <= H + 3S (S = 0 means B <= H), B <= 2C, S <= H and H <= C.
    assert fits([2_000_00], [3_000_00], [0], short=True).tolist() == [True]
    assert fits([3_000_01], [3_000_00], [0], short=True).tolist() == [False]
    assert fits([5_000_00], [2_000_00], [1_000_00], short=True).tolist() == [True]
    assert fits([5_000_01], [2_000_00], [1_000_00], short=True).tolist() == [False]
    assert fits([8_000_00], [3_000_00], c=[4_000_00], short=True).tolist() == [True]
    assert fits([8_000_01], [3_000_00], c=[4_000_00], short=True).tolist() == [False]
    assert fits([0], [3_000_00], [3_000_01], short=True).tolist() == [False]
    assert fits([0], [3_000_00], c=[2_999_99], short=True).tolist() == [False]
    # C <= B is a lower bound on B, so it is dropped: C may exceed B.
    assert fits([25_000_00], [20_000_00], c=[30_000_00]).tolist() == [False]
    assert fits([25_000_00], [20_000_00], c=[30_000_00], short=True).tolist() == [True]
    # Quarters of $30,000, $10,000, $10,000 and $10,000 with only the last
    # two credited: B = $20,000 under H + S = $40,000 and under C = $40,000.
    assert fits(
        [20_000_00], [30_000_00], [10_000_00], [40_000_00], [2], short=True
    ).tolist() == [True]
    # H must be positive and B real.
    assert fits([24_000_00], [0], short=True).tolist() == [False]
    assert fits([-1], [30_000_00], short=True).tolist() == [False]
    assert ui_wage_record_fits(
        np.float32([np.nan]),
        np.float32([100]),
        base_period_wages_can_fall_short=True,
    ).tolist() == [False]
    # With S = 0, Q = 1 or n = 1, B <= H stays exact above $131,072:
    # $150,000.01 reads two cents above $150,000.00, which a sum or a multiple
    # would allow.
    assert fits([15_000_001], [15_000_000], [0], short=True).tolist() == [False]
    assert fits([15_000_001], [15_000_000], q=[1], short=True).tolist() == [False]
    assert fits([15_000_000], [15_000_000], [0], short=True).tolist() == [True]
    assert fits([14_999_999], [15_000_000], q=[1], short=True).tolist() == [True]
    assert fits([15_000_001], [15_000_000], n=1, short=True).tolist() == [False]
    assert fits([14_999_999], [15_000_000], n=1, short=True).tolist() == [True]
    assert fits([14_999_999], [15_000_000], n=1).tolist() == [False]
    # Each claimant takes their own flag.
    assert ui_wage_record_fits(
        stored([24_000_00, 24_000_00]),
        stored([30_000_00, 30_000_00]),
        quarters_with_wages=np.int32([3, 3]),
        base_period_wages_can_fall_short=np.array([True, False]),
    ).tolist() == [True, False]


def test_each_person_is_checked_on_their_own_inputs():
    # Wages in one quarter; one cent over B <= H + 3S; four quarters.
    result = fits(
        [5_000_00, 14_000_01, 14_000_00],
        [5_000_00, 5_000_00, 5_000_00],
        [0, 3_000_00, 3_000_00],
        [5_000_00, 8_000_00, 8_000_00],
        [1, 4, 4],
    )
    assert result.tolist() == [True, False, True]


@pytest.mark.parametrize(
    "multiple", [Fraction(5, 4), Fraction(3, 2), Fraction(7, 5), Fraction(2, 5)]
)
def test_reaches_multiple_is_exact_to_the_cent(multiple):
    """Every fourth high quarter from $500 to $87,000, stored as float32.

    The least whole-cent amount that reaches the multiple passes and one cent
    less fails, whether or not the requirement has a fraction of a cent.
    """
    high = np.arange(500_01, 87_000_00, 4)
    required = -(-high * multiple.numerator // multiple.denominator)
    stored_high = whole_cents((high / 100).astype(np.float32))
    for amount, expected in ((required, True), (required - 1, False)):
        stored = whole_cents((amount / 100).astype(np.float32))
        assert (stored == amount).all()
        result = reaches_multiple(stored, float(multiple), stored_high)
        assert (result == expected).all()


def test_float32_dollars_refuse_an_exact_multiple():
    """The fault that reaches_multiple avoids, at 1.25 x $1,024.68 = $1,280.85."""
    base, high = np.float32([1_280.85]), np.float32([1_024.68])
    assert not (base >= 1.25 * high).any()
    assert reaches_multiple(whole_cents(base), 1.25, whole_cents(high)).all()


@pytest.mark.parametrize("multiple", (Fraction(5, 4), Fraction(3, 2), Fraction(7, 5)))
def test_reaches_multiple_is_only_wrong_within_the_reading_error(multiple):
    """A wrong answer needs wages within the reading error of the line.

    High quarters run from $87,400 to $2 million, so most totals are above $131,072,
    where the stored dollars no longer hold the cents and no comparison can be right
    for every record. The reading error grows with the wages: for the total and the
    high quarter together it is a cent or two at the low end and about 20 cents at
    the high end.
    """
    rng = np.random.default_rng(0)
    high = rng.integers(87_400_00, 2_000_000_00, 200_000)
    line = high * multiple.numerator // multiple.denominator
    total = line + rng.integers(-40, 41, high.size)
    high_dollars, total_dollars = np.float32(high / 100), np.float32(total / 100)
    result = reaches_multiple(
        whole_cents(total_dollars), float(multiple), whole_cents(high_dollars)
    )
    margin = total * multiple.denominator - high * multiple.numerator
    allowance = multiple.denominator * reading_error_cents(
        total_dollars
    ) + multiple.numerator * reading_error_cents(high_dollars)
    wrong = result != (margin >= 0)
    assert wrong.any()
    assert (np.abs(margin[wrong]) <= allowance[wrong]).all()


@pytest.mark.parametrize(
    "high, total, result",
    (
        # 1.5 x 87,381.40 = 131,072.10, but the total reads as 131,072.09.
        (87_381.40, 131_072.10, False),
        # 1.5 x 87,381.70 = 131,072.55, a cent more than the total, which reads as it.
        (87_381.70, 131_072.54, True),
        # Larger wages miss by more. 1.5 x 1,128,952.69 = 1,693,429.035, 14.5 cents
        # less than the total, but they read as 1,128,952.75 and 1,693,429.12.
        (1_128_952.69, 1_693_429.18, False),
        # 1.5 x 1,446,542.06 = 2,169,813.09, 21 cents more than the total, but they
        # read as 1,446,542.00 and 2,169,813.00.
        (1_446_542.06, 2_169_812.88, True),
    ),
)
def test_reaches_multiple_can_miss_either_way_above_the_cent_limit(high, total, result):
    """Known wrong answers, kept here so that the limit stays in view."""
    stored_total, stored_high = np.float32([total]), np.float32([high])
    assert (
        reaches_multiple(whole_cents(stored_total), 1.5, whole_cents(stored_high))
        == result
    ).all()


def test_whole_cents_reads_a_fraction_of_a_cent_as_the_nearest_cent():
    """Carrying wages to a later year with income growth makes such amounts."""
    assert whole_cents(np.float32([1_570.7825, 1_047.1884])).tolist() == [
        1_570_78,
        1_047_19,
    ]


def test_reaches_multiple_is_exact_when_given_single_precision():
    # Eight times every weekly amount from $39 to $746. In single precision, 8 x $43
    # came out at 34,400.0039 cents, so $344.00 was not enough.
    weekly_cents = np.arange(39, 747, dtype=np.float32) * 100
    wages = 8 * np.arange(39, 747, dtype=np.float64) * 100
    assert reaches_multiple(wages, 8, weekly_cents).all()
    assert not reaches_multiple(wages - 1, 8, weekly_cents).any()


def grown(amounts, factor):
    """Amounts as PolicyEngine Core stores them after growing with incomes."""
    return [np.float32(amount * np.float32(factor)) for amount in amounts]


# A fall, a year's growth as projected from 2026 to 2027, and several years' growth.
GROWTH = (0.9, 0.98, 1.0311717, 1.0951, 1.4)


@pytest.mark.parametrize("factor", GROWTH)
@pytest.mark.parametrize("top", [35_000_00, 130_000_00, 2_000_000_00])
@pytest.mark.parametrize("count", [2, 3, 4])
def test_equal_quarters_fit_after_growing_into_a_later_year(count, top, factor):
    quarter = np.random.default_rng(count).integers(100, top, 3_000)
    total, high = grown([stored(count * quarter), stored(quarter)], factor)
    quarters = np.full(len(quarter), count)
    # The highest two consecutive quarters are twice one, whichever they are.
    (pair,) = grown([stored(2 * quarter)], factor)
    assert ui_wage_record_fits(total, high).all()
    assert ui_wage_record_fits(total, high, quarters_with_wages=quarters).all()
    assert ui_wage_record_fits(
        total, high, highest_two_consecutive_quarter_wages=pair
    ).all()
    assert ui_wage_record_fits(total, high, high, pair, quarters).all()


@pytest.mark.parametrize("factor", GROWTH)
@pytest.mark.parametrize("count", [5, 6, 7, 8])
def test_equal_quarters_of_a_longer_base_period_fit_after_growing(count, factor):
    quarter = np.random.default_rng(count).integers(100, 130_000_00, 3_000)
    total, high = grown([stored(count * quarter), stored(quarter)], factor)
    for quarters in (None, np.full(len(quarter), count)):
        assert ui_wage_record_fits(
            total, high, quarters_with_wages=quarters, max_base_period_quarters=8
        ).all()


@pytest.mark.parametrize("factor", GROWTH)
@pytest.mark.parametrize("short", [False, True])
def test_real_records_fit_after_growing_into_a_later_year(factor, short):
    b, h, s, c, q = REAL.T
    amounts = grown([stored(x) for x in (b, h, s, c)], factor)
    # Incomes that fall can leave a quarter of a cent or a few with too little.
    held = (b - h >= 10) | (q == 1)
    fit = ui_wage_record_fits(*amounts, q, base_period_wages_can_fall_short=short)
    assert fit[held].all()


@pytest.mark.parametrize(
    "quarters, factor",
    [
        # Each other quarter's cent shrinks with incomes.
        ((1_000_22, 1, 1, 1), 0.98),
        # The same, with both amounts stored as a whole number of cents would be.
        ((33_447_78, 1, 1, 1), 0.98),
        # Both amounts then read as $25,779.38.
        ((25_000_08, 1), 1.0311717),
        # The amounts entered were stored at twice today's spacing.
        ((4_103_24, 2), 0.98),
        ((18_000_20, 18_000_20, 18_000_20), 1.0311717),
        # B, $912.33, is stored as a whole number of cents would be. H is not.
        ((1_013_68, 1, 1), 0.9),
        # Each cent is worth 0.8 of one.
        ((3_000_00, 1, 1, 1), 0.8),
    ],
)
def test_a_grown_record_fits(quarters, factor):
    quarters = [*quarters, *[0] * (4 - len(quarters))]
    b, h, s, c, q = record(quarters)
    b, h, s, c = grown([stored(x) for x in (b, h, s, c)], factor)
    assert ui_wage_record_fits(b, h, quarters_with_wages=q)
    assert ui_wage_record_fits(b, h, s, c, q)


@pytest.mark.parametrize(
    "total, quarter, count, options",
    [
        # Alaska, with an extended base period. The first is stored as whole cents
        # would be, and the second is not.
        (41_406_35, 8_281_27, 5, dict(max_base_period_quarters=8)),
        (5_144_70, 1_028_94, 5, dict(max_base_period_quarters=8)),
        # Texas, on a repeat claim.
        (27_300_00, 9_100_00, 3, dict(base_period_wages_can_fall_short=True)),
    ],
)
def test_a_grown_record_fits_under_the_options(total, quarter, count, options):
    b, h = grown([stored(total), stored(quarter)], 1.0311717)
    assert ui_wage_record_fits(b, h, quarters_with_wages=count, **options)


def test_shrunk_cents_in_a_longer_base_period():
    # $3,000 and four to seven quarters of a cent, after incomes fell by a tenth.
    for cents in (4, 5, 6, 7):
        b, h = grown([stored(3_000_00 + cents), stored(3_000_00)], 0.9)
        counted = dict(quarters_with_wages=cents + 1, max_base_period_quarters=8)
        assert ui_wage_record_fits(b, h, **counted)
    # A tenth of a cent is too little for four more quarters.
    assert not ui_wage_record_fits(np.float32(2_700.001), h, **counted)


def test_cents_that_shrank_can_still_be_refused():
    # A limit of the check: $2,500 and five quarters of a cent, after incomes fell
    # by a fifth, are stored as $2,000 and $2,000.04, four cents for five quarters.
    b, h = grown([stored(2_500_05), stored(2_500_00)], 0.8)
    assert not ui_wage_record_fits(
        b, h, quarters_with_wages=6, max_base_period_quarters=8
    )


def test_a_grown_total_that_no_record_gives_fails():
    # Four quarters of $5,150.1339 give $20,600.5356. Rounding an even split explains
    # two cents, or four if incomes doubled since, and storage 0.59. The next total
    # that can be stored is too much, though both amounts have a fraction of a cent.
    high = np.float32([5_150.1339, 5_150.1339])
    total = np.float32([20_600.5356, 20_600.58203125])
    assert ui_wage_record_fits(total, high).tolist() == [True, False]
    # This total is 4.69 cents above four quarters, and the one before it 4.49.
    high = np.float32([4_894.181640625] * 2)
    total = np.float32([19_576.771484375, 19_576.7734375])
    assert ui_wage_record_fits(total, high).tolist() == [True, False]


def test_a_grown_record_needs_wages_in_each_quarter_it_counts():
    amount = np.float32(5_150.1339)
    assert ui_wage_record_fits(amount, amount, quarters_with_wages=1)
    for quarters in (2, 3, 4):
        assert not ui_wage_record_fits(amount, amount, quarters_with_wages=quarters)
