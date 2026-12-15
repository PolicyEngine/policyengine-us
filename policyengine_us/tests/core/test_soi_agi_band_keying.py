"""Check the IRS SOI Table 1.1 calibration amounts at their tax-year anchor."""

from datetime import date
from pathlib import Path

import pytest
import yaml

from policyengine_us.system import system as SYSTEM

SOI_AGI_FILE = (
    Path(__file__).resolve().parents[2]
    / "parameters/calibration/gov/irs/soi/agi/total_agi.yaml"
)
SCALE = SYSTEM.parameters.calibration.gov.irs.soi.agi.total_agi


def _amount_values():
    parameter = yaml.safe_load(SOI_AGI_FILE.read_text())
    return [bracket["amount"]["values"] for bracket in parameter["brackets"]]


def test_soi_agi_band_holds_published_values_in_2020():
    amounts = _amount_values()
    key = date(2020, 1, 1)
    assert all(key in values for values in amounts)
    assert SCALE("2020-01-01").amounts == [values[key] for values in amounts]
    # Table 1.1, TBL11 row 29, column 3: $824,093,126 thousand * 1,000.
    assert SCALE("2020-01-01").amounts[-1] == 824_093_126_000


def test_soi_agi_band_uprates_from_its_latest_value():
    latest = max(max(values) for values in _amount_values()).year
    index = SYSTEM.parameters.calibration.gov.cbo.income_by_source.adjusted_gross_income
    anchor = f"{latest}-01-01"
    later = f"{latest + 5}-01-01"
    growth = index(later) / index(anchor)
    assert SCALE(later).amounts == pytest.approx(
        [amount * growth for amount in SCALE(anchor).amounts]
    )


def test_soi_agi_band_backdates_the_2020_amounts():
    anchor = SCALE("2020-01-01")
    for year in range(2015, 2020):
        earlier = SCALE(f"{year}-01-01")
        assert earlier.thresholds == anchor.thresholds
        assert earlier.amounts == anchor.amounts
