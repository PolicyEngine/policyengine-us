import numpy as np
from policyengine_core.parameters import Parameter

from policyengine_us.system import system

from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    highest_possible_prior_maximum,
    highest_prior_maximum,
    meets_prior_amount_test,
)


def test_a_negative_start_day_needs_the_reported_amount_or_last_years_test():
    maximum = Parameter("maximum", {"2025-01-01": 350})
    days = np.array([-304, -1, 0, 1, 4, -304, -304])
    prior = np.array([0, 0, 0, 0, 0, 300, 300], dtype=np.float32)
    pay = np.array([1e5, 1e5, 2_800, 2_800, 2_799.99, 2_400, 2_399.99])
    passes = meets_prior_amount_test(pay, 8, prior, maximum, 2026, start_day=days)
    assert passes.tolist() == [False, False, True, True, False, True, False]
    # With the new amount passed, a claim from 2025 is tested by 2024's 320: 8 x 320 =
    # 2,560.
    maximum = Parameter("maximum", {"2024-01-01": 320, "2025-01-01": 350})
    new = np.full(7, 400, dtype=np.float32)
    pay = np.array([2_560, 2_559.99, 2_800, 2_800, 2_799.99, 2_400, 2_399.99])
    passes = meets_prior_amount_test(pay, 8, prior, maximum, 2026, new, days)
    assert passes.tolist() == [True, False, True, True, False, True, False]


def test_prior_maximum_includes_midyear_increases_and_survives_a_cut():
    maximum = Parameter(
        "maximum",
        {
            "2025-01-01": 350,
            "2025-07-01": 400,
            "2026-01-01": 300,
            "2027-01-01": 500,
        },
    )
    assert highest_prior_maximum(maximum, 2025) == 350
    assert highest_prior_maximum(maximum, 2026) == 400
    assert highest_prior_maximum(maximum, 2027) == 400
    assert highest_prior_maximum(maximum, 2028) == 500


def test_year_end_lookups_capture_every_recorded_peak():
    states = system.parameters.gov.states
    for maximum in (
        states.ak.dol.unemployment_insurance.wba.max_amount,
        states.id.dol.unemployment_insurance.wba.maximum,
        states.ut.dws.unemployment_insurance.wba.max_amount,
        states.ms.mdes.unemployment_insurance.wba.max_amount,
        states.sc.dew.unemployment_insurance.wba.max_amount,
        states.nv.detr.unemployment_insurance.wba.max_amount,
    ):
        for entry in maximum.values_list:
            year = int(entry.instant_str[:4]) + 1
            assert highest_prior_maximum(maximum, year) >= entry.value, maximum.name


def test_the_start_day_sets_the_highest_possible_prior_maximum():
    maximum = system.parameters.gov.states.ut.dws.unemployment_insurance.wba.max_amount
    for year in range(2015, 2031):
        january_1 = np.datetime64(f"{year}-01-01")
        length = int((np.datetime64(f"{year + 1}-01-01") - january_1).astype(int))
        days = np.array([*range(-364, 0), *range(1, length + 1)])
        offsets = np.where(days < 0, days, days - 1).astype("timedelta64[D]")
        latest = january_1 + offsets - np.timedelta64(364, "D")
        # The maximums rise every year, so the latest possible start has the highest.
        expected = [
            maximum(str(max(day, np.datetime64("2014-01-01")))) for day in latest
        ]
        found = highest_possible_prior_maximum(maximum, year, days)
        assert found.tolist() == expected, year
        undated = highest_possible_prior_maximum(maximum, year, np.array([0, 1, 999]))
        assert undated.tolist() == [expected[364], expected[364], expected[-1]]
