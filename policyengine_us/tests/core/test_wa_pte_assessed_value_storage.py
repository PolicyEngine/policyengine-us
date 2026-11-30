import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize(
    "income, assessed_value, expected",
    [
        # Tier 1: 60% of $30,000,004.
        (60_000, 30_000_004, 18_000_002.40),
        # Tier 2: 35% of the value, between the $50,000 floor and $70,000 cap.
        (60_001, 180_000, 63_000),
        (60_001, 180_002.50, 63_000.875),
    ],
)
def test_exempt_assessed_value_is_exact_in_calculated_array(
    income, assessed_value, expected
):
    situation = {
        "people": {"claimant": {"wa_pte_assessment_year_age": 61}},
        "tax_units": {
            "claim": {
                "members": ["claimant"],
                "wa_pte_owner_occupant": True,
                "wa_pte_reported_combined_disposable_income": income,
                "wa_pte_assessor_approved_value": assessed_value,
            }
        },
        "households": {
            "home": {
                "members": ["claimant"],
                "state_code": "WA",
                "county_fips": "53033",
            }
        },
    }
    simulation = Simulation(situation=situation, default_input_period=2025)
    exempt_value = simulation.calculate(
        "wa_pte_additional_regular_tax_exempt_assessed_value", 2025
    )

    assert exempt_value.item() == expected
