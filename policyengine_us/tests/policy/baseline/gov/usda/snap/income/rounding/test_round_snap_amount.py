"""round_snap_amount takes a single number, arrays of any shape, and arguments
that only have their full shape together."""

import numpy as np
import pytest

from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    DROP_CENTS,
    DROP_STORED_CENTS,
    KEEP_CENTS,
    ROUND_HALF_UP,
    ROUND_TO_CENTS,
    round_snap_amount,
)


@pytest.mark.parametrize(
    "method, expected",
    [
        (KEEP_CENTS, 1.508),
        (ROUND_HALF_UP, 2),
        (DROP_CENTS, 1),
        (DROP_STORED_CENTS, 1),
        (ROUND_TO_CENTS, 1.51),
    ],
)
def test_single_number(method, expected):
    rounded = round_snap_amount(1.508, method)
    assert np.shape(rounded) == ()
    assert rounded == expected


def test_more_than_one_dimension():
    amount = np.array([[1.5, 2.4], [0, -3.6]])
    method = np.array([ROUND_HALF_UP, DROP_CENTS])
    assert round_snap_amount(amount, method).tolist() == [[2, 2], [0, -3]]


def test_list_of_methods_changes_nothing():
    assert round_snap_amount(np.array([1.508]), [ROUND_HALF_UP]).tolist() == [1.508]


def test_is_yearly_can_widen_the_shape():
    # 24,587.99 a year is stored as an amount a little under 2,049 a month.
    amount = np.array([24_587.99], dtype=np.float32) / 12
    is_yearly = np.array([[True], [False]])
    assert round_snap_amount(amount, DROP_CENTS, is_yearly).tolist() == [
        [2_048],
        [2_049],
    ]
