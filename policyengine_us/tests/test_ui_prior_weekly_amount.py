from types import SimpleNamespace

from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    highest_prior_maximum,
)


def test_prior_maximum_includes_midyear_increases_and_survives_a_cut():
    maximum = SimpleNamespace(
        values_list=[
            SimpleNamespace(instant_str="2027-01-01", value=500),
            SimpleNamespace(instant_str="2026-01-01", value=300),
            SimpleNamespace(instant_str="2025-07-01", value=400),
            SimpleNamespace(instant_str="2025-01-01", value=350),
        ]
    )
    assert highest_prior_maximum(maximum, 2025) == 350
    assert highest_prior_maximum(maximum, 2026) == 400
    assert highest_prior_maximum(maximum, 2027) == 400
    assert highest_prior_maximum(maximum, 2028) == 500
