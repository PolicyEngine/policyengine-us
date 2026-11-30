from policyengine_us import Simulation


def test_exempt_assessed_value_keeps_cents_in_calculated_array():
    situation = {
        "people": {"claimant": {"wa_pte_assessment_year_age": 61}},
        "tax_units": {
            "claim": {
                "members": ["claimant"],
                "wa_pte_owner_occupant": True,
                "wa_pte_reported_combined_disposable_income": 60_000,
                "wa_pte_assessor_approved_value": 30_000_004,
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

    assert exempt_value.item() == 18_000_002.40
