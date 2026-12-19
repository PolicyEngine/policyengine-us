"""Monthly CCAP calculations cannot distinguish changes within October."""

from pathlib import Path

import pytest
from policyengine_core.parameters import ParameterNode

# Read just the copay tables before the US system backdates the earliest values.
BIWEEKLY = ParameterNode(
    "biweekly",
    directory_path=str(
        Path(__file__).resolve().parents[1]
        / "parameters/gov/states/mn/dcyf/ccap/copay/biweekly"
    ),
)


@pytest.mark.parametrize(
    "size, income, fee_2023, fee_2024, fee_2025",
    [
        # Annual income and biweekly copays from DHS-6413L, M and N.
        (2, 30_000, 34, 35, 31),
        (3, 30_000, 31, 32, 34),
        (4, 31_200, 35, 38, 2),
        (5, 36_580, 41, 44, 2),
        (6, 42_500, 46, 51, 2),
        (7, 51_514, 54, 52, 54),
        (7, 35_505, 2, 2, 0),
        (8, 55_104, 64, 55, 58),
        (9, 69_703, 87, 80, 81),
        (10, 75_000, 113, 94, 86),
        (11, 75_000, 93, 96, 84),
        (12, 85_000, 160, 129, 106),
        (13, 100_000, 267, 194, 186),
    ],
)
def test_mn_ccap_copay_effective_dates(size, income, fee_2023, fee_2024, fee_2025):
    schedule = getattr(BIWEEKLY, f"size_{size}")
    # CCAP Policy Manual § 6.21. DHS-6413L is the first published table here.
    assert not schedule("2023-10-01").thresholds
    assert schedule("2023-10-02").calc(income) == fee_2023
    assert schedule("2024-10-13").calc(income) == fee_2023
    assert schedule("2024-10-14").calc(income) == fee_2024
    assert schedule("2025-10-12").calc(income) == fee_2024
    assert schedule("2025-10-13").calc(income) == fee_2025
