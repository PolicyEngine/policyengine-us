from policyengine_core.parameters import Parameter

from policyengine_us.system import system

from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    highest_prior_maximum,
)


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
        states.ut.dws.unemployment_insurance.wba.earlier_claim_max_amount,
        states.ms.mdes.unemployment_insurance.wba.max_amount,
        states.sc.dew.unemployment_insurance.wba.max_amount,
        states.nv.detr.unemployment_insurance.wba.max_amount,
    ):
        for entry in maximum.values_list:
            year = int(entry.instant_str[:4]) + 1
            assert highest_prior_maximum(maximum, year) >= entry.value, maximum.name


def test_utah_keeps_both_maximums_equal_from_2026_on():
    wba = system.parameters.gov.states.ut.dws.unemployment_insurance.wba
    for year in range(2026, 2051):
        for day in ("01-01", "12-31"):
            instant = f"{year}-{day}"
            assert wba.earlier_claim_max_amount(instant) == wba.max_amount(instant)
