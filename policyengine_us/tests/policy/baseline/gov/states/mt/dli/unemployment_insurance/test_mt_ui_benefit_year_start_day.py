"""Montana reads the claim's start day as plain numbers, whatever the array's type.

Core keeps an ndarray subclass that is given as input, and YAML cases can't enter one.
"""

import numpy as np
import pytest
from policyengine_core.periods import period as make_period

from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    read_at_claim_start,
)


def claim_starts(days):
    # In place of parameters, read each person's date itself.
    return read_at_claim_start(
        lambda variable, period: days,
        make_period(2027),
        lambda date: date,
        lambda date: date,
    ).tolist()


def test_a_masked_array_without_a_masked_day_reads_as_plain_days():
    days = np.array([-208, 3], dtype=np.int32)
    expected = ["2026-06-07", "2027-01-03"]
    assert claim_starts(days) == expected
    assert claim_starts(np.ma.masked_array(days, mask=False)) == expected


def test_a_masked_day_is_refused():
    days = np.ma.masked_array(np.array([-208, 3], dtype=np.int32), mask=[False, True])
    with pytest.raises(ValueError):
        claim_starts(days)
