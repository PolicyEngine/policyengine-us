"""Verify the intramonth rate change that monthly household tests cannot see."""

from pathlib import Path

from policyengine_core.parameters import Parameter, ParameterNode


def test_mn_ccap_provider_rate_effective_dates():
    rates = ParameterNode(
        "rates",
        directory_path=str(
            Path(__file__).resolve().parents[2]
            / "parameters/gov/states/mn/dcyf/ccap/rates"
        ),
    )
    # Minn. Stat. 142E.17, subd. 1(b), keeps the October 2023 schedule in
    # force until the first full service period of 2025.
    prior_start, current_start = "2023-10-30", "2025-01-06"
    series = [
        rate
        for table in (rates.full_day, rates.hourly, rates.weekly, rates.lnl_hourly)
        for rate in table.get_descendants()
        if isinstance(rate, Parameter)
    ]
    # 87 counties, 4 ages, 3 units for each of 2 licensed settings and LNL hourly.
    assert len(series) == 87 * 4 * (3 * 2 + 1)
    for rate in series:
        amounts = {
            value.instant_str: value.value
            for value in rate.values_list
            if prior_start <= value.instant_str <= current_start
        }
        # Check the dates even where both schedules pay the same amount.
        assert set(amounts) == {prior_start, current_start}, rate.name
        assert rate("2025-01-05") == amounts[prior_start], rate.name
        assert rate(current_start) == amounts[current_start], rate.name

    # DHS-6441E, PDF pp. 2-3, and DHS-6441F, PDF pp. 5-6.
    cases = (
        ("full_day.FAMILY_CHILD_CARE.INFANT.AITKIN_COUNTY_MN", 40, 45),
        ("full_day.CHILD_CARE_CENTER.INFANT.BECKER_COUNTY_MN", 59, 67.5),
        ("weekly.FAMILY_CHILD_CARE.INFANT.AITKIN_COUNTY_MN", 185, 205),
        ("hourly.CHILD_CARE_CENTER.INFANT.AITKIN_COUNTY_MN", 4, 5.85),
        # Minn. Stat. 142E.17, subd. 2(b): 90% of $170 / 50 and $190 / 50.
        ("lnl_hourly.PRESCHOOL.AITKIN_COUNTY_MN", 3.06, 3.42),
        ("lnl_hourly.SCHOOL_AGE.AITKIN_COUNTY_MN", 2.7, 3.15),
    )
    for path, prior, current in cases:
        rate = rates.get_child(path)
        assert rate(prior_start) == prior
        assert rate("2025-01-01") == prior
        assert rate("2025-01-05") == prior
        assert rate(current_start) == current
        assert rate("2026-01-01") == current
