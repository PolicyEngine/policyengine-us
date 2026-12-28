"""Keys for co-parents stay exact in simulations of survey size.

YAML can't show this: int32 keys only wrap past about 46,000 people. The test
uses arrays alone and builds no model.
"""

import numpy as np

from policyengine_us.variables.gov.states.wv.dhhr.works.eligibility.wv_works_has_specified_relative import (
    co_parent_keys,
)


def test_co_parent_keys_do_not_overflow():
    # Families of two parents and a child who is linked to both.
    count = 150_000
    first = np.full(count, -1, dtype=np.int32)
    second = np.full(count, -1, dtype=np.int32)
    first[2::3] = np.arange(0, count, 3)
    second[2::3] = np.arange(1, count, 3)

    keys = co_parent_keys(first, second, count)

    pairs = {(key // count, key % count) for key in keys.tolist()}
    fathers = range(0, count, 3)
    assert pairs == {(row, row + 1) for row in fathers} | {
        (row + 1, row) for row in fathers
    }


def test_co_parent_keys_need_two_linked_parents():
    first = np.array([-1, 0, -1], dtype=np.int32)
    second = np.array([-1, -1, 0], dtype=np.int32)

    assert co_parent_keys(first, second, 3).size == 0
