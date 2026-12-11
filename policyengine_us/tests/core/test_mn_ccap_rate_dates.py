"""Verify the intramonth rate change that monthly household tests cannot see."""

from pathlib import Path

from policyengine_core.parameters import ParameterNode


def test_mn_ccap_provider_rate_effective_dates():
    rates = ParameterNode(
        "rates",
        directory_path=str(
            Path(__file__).resolve().parents[2]
            / "parameters/gov/states/mn/dcyf/ccap/rates"
        ),
    )
    # DHS-6441E, PDF pp. 2-3 (Oct. 30, 2023), and DHS-6441F, PDF pp. 5-6
    # (Jan. 6, 2025). Minn. Stat. 142E.17, subd. 1(b), keeps the earlier
    # schedule in force until the first full service period of 2025.
    cases = (
        ("full_day.FAMILY_CHILD_CARE.INFANT.AITKIN_COUNTY_MN", 40, 45),
        ("full_day.CHILD_CARE_CENTER.INFANT.BECKER_COUNTY_MN", 59, 67.5),
        ("weekly.FAMILY_CHILD_CARE.INFANT.AITKIN_COUNTY_MN", 185, 205),
        ("hourly.CHILD_CARE_CENTER.INFANT.AITKIN_COUNTY_MN", 4, 5.85),
        ("lnl_hourly.SCHOOL_AGE.AITKIN_COUNTY_MN", 2.7, 3.15),
    )
    for path, prior, current in cases:
        rate = rates.get_child(path)
        assert rate("2023-10-30") == prior
        assert rate("2025-01-01") == prior
        assert rate("2025-01-05") == prior
        assert rate("2025-01-06") == current
        assert rate("2026-01-01") == current
