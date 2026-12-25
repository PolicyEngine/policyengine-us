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
        ("IA", "2023-10-13"),
        ("MA", "2017-01-01"),
        ("NY_NYC", "2022-12-11"),
        ("NY_NAS", "2022-12-11"),
        ("NY_ONY", "2022-12-11"),
        ("TX", "2024-10-01"),
        ("UT", "2026-07-01"),
    ],
)
def test_one_bill_start_date(region, start):
    rule = load_parameter_file(str(LIMITED / "one_bill.yaml")).children[region]
    previous_day = date.fromisoformat(start) - timedelta(days=1)
    assert rule(previous_day.isoformat()) is False
    assert rule(start) is True
