"""Check exact dates even when a deemed heating allowance takes priority."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from policyengine_core.parameters import load_parameter_file

LIMITED = Path(__file__).parents[4] / (
    "parameters/gov/usda/snap/income/deductions/utility/limited"
)


@pytest.mark.parametrize(
    "region,start",
    [
        ("IA", "2014-01-01"),
        ("MA", "2017-01-01"),
        ("NY_NYC", "2016-10-01"),
        ("NY_NAS", "2016-10-01"),
        ("NY_ONY", "2016-10-01"),
        ("TX", "2015-10-01"),
        ("UT", "2020-03-01"),
    ],
)
def test_one_bill_start_date(region, start):
    rule = load_parameter_file(str(LIMITED / "one_bill.yaml")).children[region]
    previous_day = date.fromisoformat(start) - timedelta(days=1)
    assert rule(previous_day.isoformat()) is False
    assert rule(start) is True
