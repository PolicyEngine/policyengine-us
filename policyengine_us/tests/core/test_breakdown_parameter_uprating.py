"""Check Core's uprating of filing-status parameter children.

Household YAML tests cannot read parameter values directly. These tests reuse
the built system to check projections, rounding and preservation of authored
values without constructing another model or household simulation.
"""

from pathlib import Path

import pytest
import yaml
from hypothesis import example, given, settings
from hypothesis import strategies as st
from policyengine_core.parameters import get_parameter

from policyengine_us.system import system


STATUSES = (
    "SINGLE",
    "SEPARATE",
    "JOINT",
    "HEAD_OF_HOUSEHOLD",
    "SURVIVING_SPOUSE",
)
CO_PATH = "gov.states.co.tax.income.subtractions.collegeinvest_contribution.max_amount"
# Section 151(d)(3) phases personal exemptions out above this section 68(b)
# applicable amount, which also limits itemized deductions.
APPLICABLE_AMOUNT_PATH = "gov.irs.deductions.itemized.limitation.applicable_amount"
BIDEN_PATH = "gov.contrib.biden.budget_2025.capital_gains.income_threshold"
APPLICABLE_AMOUNT_ANCHORS = {
    "SINGLE": 406_200,
    "SEPARATE": 243_700,
    "JOINT": 487_400,
    "HEAD_OF_HOUSEHOLD": 446_800,
    "SURVIVING_SPOUSE": 487_400,
}
PARAMETER_ROOT = Path(__file__).resolve().parents[2] / "parameters"
PROPERTY_SETTINGS = {
    "max_examples": 20,
    "deadline": None,
    "derandomize": True,
    "database": None,
}


def _value(path, status, year):
    return get_parameter(system.parameters, f"{path}.{status}")(f"{year}-01-01")


def _irs_factor(year, anchor_year):
    index = system.parameters.gov.irs.uprating
    return index(f"{year}-01-01") / index(f"{anchor_year}-01-01")


def _authored_values():
    cases = []
    for path in (CO_PATH, APPLICABLE_AMOUNT_PATH, BIDEN_PATH):
        filename = PARAMETER_ROOT / f"{path.replace('.', '/')}.yaml"
        data = yaml.safe_load(filename.read_text())
        for status in STATUSES:
            for date, entry in data[status]["values"].items():
                value = entry["value"] if isinstance(entry, dict) else entry
                cases.append((path, status, str(date), value))
    return tuple(cases)


AUTHORED_VALUES = _authored_values()


@pytest.mark.parametrize("status", STATUSES)
def test_colorado_2027_projects_from_published_2026_limit(status):
    # Colorado publishes $39,200 for joint filers and $26,200 otherwise.
    # The retained IRS-index proxy rounds the projected amount to $100.
    # The 2027 and 2026 index values average 12 months summing to 2,190.008
    # and 2,125.365:
    # 26,200 * 2,190.008 / 2,125.365 = 26,996.8733 -> 27,000.
    # 39,200 * 2,190.008 / 2,125.365 = 40,392.2684 -> 40,400.
    anchor = 39_200 if status == "JOINT" else 26_200
    expected = 40_400 if status == "JOINT" else 27_000
    assert _value(CO_PATH, status, 2027) == expected
    assert expected > anchor


@pytest.mark.parametrize("status", STATUSES)
def test_applicable_amount_2036_projects_after_last_cbo_forecast(status):
    # Use CBO's 2035 forecasts as anchors. Under historical IRC 68(b), round
    # down to $50; separate filers receive half the joint amount.
    # After its last observed month, the index follows CBO's chained CPI-U
    # projection, so multiply by 217.68 / 213.471, then round down:
    # single: 406,200 * factor = 414,209.031 -> 414,200;
    # separate: 243,700 * factor = 248,505.024 -> 248,500;
    # joint/surviving spouse: 487,400 * factor = 497,010.048 -> 497,000;
    # head of household: 446,800 * factor = 455,609.539 -> 455,600.
    expected = {
        "SINGLE": 414_200,
        "SEPARATE": 248_500,
        "JOINT": 497_000,
        "HEAD_OF_HOUSEHOLD": 455_600,
        "SURVIVING_SPOUSE": 497_000,
    }[status]
    assert _value(APPLICABLE_AMOUNT_PATH, status, 2036) == expected
    assert expected > APPLICABLE_AMOUNT_ANCHORS[status]


@pytest.mark.parametrize("status", STATUSES)
def test_biden_2025_projects_from_proposed_2024_threshold(status):
    # Treasury proposes indexing $1 million ($500,000 for separate filers)
    # after 2024 in its FY2025 proposal, without specifying a rounding interval.
    # 1,000,000 * 2,077.121 / 2,021.359 = 1,027,586.3911358645;
    # separate filers receive half: 513,793.1955679323.
    anchor = 500_000 if status == "SEPARATE" else 1_000_000
    expected = 513_793.1955679323 if status == "SEPARATE" else 1_027_586.3911358645
    assert _value(BIDEN_PATH, status, 2025) == pytest.approx(
        expected, rel=1e-12, abs=1e-8
    )
    assert expected > anchor


@settings(**PROPERTY_SETTINGS)
@given(year=st.integers(2027, 2100), status=st.sampled_from(STATUSES))
@example(year=2100, status="SEPARATE")
def test_colorado_projection_rounding_bounds_and_order(year, status):
    anchor = 39_200 if status == "JOINT" else 26_200
    value = _value(CO_PATH, status, year)
    unrounded = anchor * _irs_factor(year, 2026)
    assert value % 100 == 0
    assert abs(value - unrounded) <= 50
    assert value >= _value(CO_PATH, status, year - 1)
    assert value > anchor
    assert _value(CO_PATH, "SURVIVING_SPOUSE", year) == _value(CO_PATH, "SINGLE", year)


@settings(**PROPERTY_SETTINGS)
@given(year=st.integers(2036, 2100), status=st.sampled_from(STATUSES))
@example(year=2100, status="SEPARATE")
@example(year=2043, status="SEPARATE")
def test_applicable_amount_projection_rounding_bounds_and_order(year, status):
    assert system.parameters.gov.irs.income.exemption.suspended(f"{year}-01-01")
    value = _value(APPLICABLE_AMOUNT_PATH, status, year)
    interval = 25 if status == "SEPARATE" else 50
    unrounded = APPLICABLE_AMOUNT_ANCHORS[status] * _irs_factor(year, 2035)
    assert value % interval == 0
    assert 0 <= unrounded - value < interval
    assert value >= _value(APPLICABLE_AMOUNT_PATH, status, year - 1)
    assert value > APPLICABLE_AMOUNT_ANCHORS[status]
    joint = _value(APPLICABLE_AMOUNT_PATH, "JOINT", year)
    assert _value(APPLICABLE_AMOUNT_PATH, "SEPARATE", year) == joint / 2
    assert _value(APPLICABLE_AMOUNT_PATH, "SURVIVING_SPOUSE", year) == joint


@settings(**PROPERTY_SETTINGS)
@given(year=st.integers(2025, 2100), status=st.sampled_from(STATUSES))
@example(year=2100, status="SEPARATE")
def test_biden_projection_tracks_index_and_filing_status_ratios(year, status):
    assert not system.parameters.gov.contrib.biden.budget_2025.capital_gains.active(
        f"{year}-01-01"
    )
    anchor = 500_000 if status == "SEPARATE" else 1_000_000
    value = _value(BIDEN_PATH, status, year)
    assert value / anchor == pytest.approx(_irs_factor(year, 2024), rel=1e-12)
    assert value >= _value(BIDEN_PATH, status, year - 1)
    assert value > anchor
    joint = _value(BIDEN_PATH, "JOINT", year)
    assert _value(BIDEN_PATH, "SEPARATE", year) == pytest.approx(joint / 2, rel=1e-12)
    for same_threshold in ("SINGLE", "HEAD_OF_HOUSEHOLD", "SURVIVING_SPOUSE"):
        assert _value(BIDEN_PATH, same_threshold, year) == joint


@pytest.mark.parametrize("case", AUTHORED_VALUES)
def test_uprating_preserves_authored_values(case):
    path, status, date, expected = case
    actual = get_parameter(system.parameters, f"{path}.{status}")(date)
    assert actual == expected
