from itertools import product

import numpy as np
import pytest

from policyengine_us.variables.gov.states._ui_wages_left import ui_wages_left_fit

AMOUNTS = (0, 0.01, 0.02, 700, 1_500.25)


def dollars(*values):
    return np.array(values, dtype=np.float32)


def fits(full, left, named, count, factor=1):
    """Whether two wage records, given as quarters in calendar order, fit.

    The factor is the growth in incomes, as Core applies it to stored amounts.
    """
    factor = np.float32(factor)
    high, high_left = (sorted(r, reverse=True)[:named] for r in (full, left))
    counts = [np.array([sum(q > 0 for q in r)]) for r in (full, left)] if count else ()
    return ui_wages_left_fit(
        dollars(sum(full)) * factor,
        dollars(sum(left)) * factor,
        tuple(dollars(q) * factor for q in high),
        tuple(dollars(q) * factor for q in high_left),
        *counts,
    )[0]


# As entered, after falls in incomes, with 2026 to 2027's projected growth, and more.
@pytest.mark.parametrize("factor", [1, 0.8, 0.95, 1.0311717, 1.3])
@pytest.mark.parametrize("named", [1, 2, 3])
@pytest.mark.parametrize("count", [True, False])
def test_every_record_that_taking_wages_out_gives_fits(named, count, factor):
    full = (1_500.25, 700, 0.02, 0.01)
    for left in product(AMOUNTS, repeat=4):
        if any(left) and all(a <= b for a, b in zip(left, full)):
            assert fits(full, left, named, count, factor), left


@pytest.mark.parametrize("factor", [1, 0.8, 0.95, 1.0311717, 1.3])
def test_records_that_lose_a_quarter_of_a_cent_fit(factor):
    # The first two were refused after growth when amounts were read in whole cents.
    for full, left in (
        ((0.01, 3_001, 1_000, 1_000), (0, 2_000, 1_000, 1_000)),
        ((10_000, 8_000, 0.01, 0), (9_000, 8_000, 0, 0)),
        ((16_265.63, 2_463.71, 0.01, 0), (2_578.97, 2_463.71, 0, 0)),
        ((9_000, 9_000, 9_000, 0.01), (9_000, 9_000, 9_000, 0)),
    ):
        assert fits(full, left, 1, True, factor), (full, left)


def test_shrunk_cents_that_can_still_be_refused():
    # A limit of the check: after incomes fell by a third, the stored total of $3,000
    # and three quarters of a cent is $2,000.02, two cents for three lost quarters.
    assert not fits((3_000, 0.01, 0.01, 0.01), (3_000, 0, 0, 0), 1, True, 2 / 3)


@pytest.mark.parametrize(
    "high, total, quarters, high_left, total_left, quarters_left",
    [
        (5_000, 9_000, 3, 5_000.01, 9_000, 3),  # The highest quarter rises.
        (5_000, 9_000, 3, 4_000, 9_000.01, 3),  # The total rises.
        (5_000, 9_000, 2, 4_000, 7_000, 3),  # The count rises.
        (5_000, 9_000, 3, 3_000, 7_000, 2),  # The lost quarter had no wages.
        (5_000, 9_000, 3, 3_000, 7_000.01, 3),  # The other quarters rise.
    ],
)
def test_records_that_taking_wages_out_cannot_give(
    high, total, quarters, high_left, total_left, quarters_left
):
    assert not ui_wages_left_fit(
        dollars(total),
        dollars(total_left),
        (dollars(high),),
        (dollars(high_left),),
        np.array([quarters]),
        np.array([quarters_left]),
    )[0]


def test_second_highest_quarter_cannot_rise():
    assert not ui_wages_left_fit(
        dollars(9_000),
        dollars(7_000),
        (dollars(5_000), dollars(2_000)),
        (dollars(3_000), dollars(2_000.01)),
    )[0]


@pytest.mark.parametrize(
    "full, left, named, count",
    [
        # Each is a real record in which a stored amount above $131,072 is off by
        # cents or dollars.
        ((16_761_217.01 + 16_000, 12_001.98), (16_000, 12_001.98), 1, False),
        ((0.01, 300_000.36, 2_000.78), (0, 20_000.36, 2_000.78), 1, True),
        ((16_777_219, 10_002), (0, 10_002), 2, False),
        ((16_777_216, 1, 1_500, 1_500), (0, 0, 1_500, 1_500), 3, True),
        ((150_000.01, 0.01), (150_000.01, 0), 1, True),
    ],
)
def test_large_records_that_storage_rounds_fit(full, left, named, count):
    assert fits(full, left, named, count)


def test_how_far_the_other_quarters_can_rise():
    # The most cents that three storage roundings of the four amounts can explain, and
    # one more. The highest quarter falls by $1,000, and the total by a little less.
    for high, total, most in (
        (5_000, 16_000, 0),
        (5_000, 40_000, 1),
        (90_000, 200_000, 7),
    ):
        for cents, expected in ((most, True), (most + 1, False)):
            assert (
                ui_wages_left_fit(
                    dollars(total),
                    dollars(total - 1_000 + cents / 100),
                    (dollars(high),),
                    (dollars(high - 1_000),),
                )[0]
                == expected
            ), (total, cents)


def test_storage_rounding_does_not_excuse_a_real_rise():
    # The other quarters rise by $1,000, far more than storage can explain.
    assert not ui_wages_left_fit(
        dollars(302_001.16),
        dollars(23_001.14),
        (dollars(300_000.36),),
        (dollars(20_000.36),),
        np.array([2]),
        np.array([2]),
    )[0]
