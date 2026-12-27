import numpy as np
import pytest

from policyengine_us import Simulation
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled.wa_pte_additional_regular_tax_exempt_assessed_value import (
    four_decimal_product,
)


@pytest.mark.parametrize(
    "income, assessed_value, expected",
    [
        # Tier 1: 60% of $30,000,004.
        (60_000, 30_000_004, 18_000_002.40),
        # Tier 2: 35% of the value, between the $50,000 floor and $70,000 cap.
        (60_001, 180_000, 63_000),
        (60_001, 180_002.50, 63_000.875),
        # Above the rounding limit the product is kept: 60% of the amount.
        (60_000, 100_000_000_000_001.25, 60_000_000_000_000.75),
        # The residence bound returns the approved value unrounded.
        (60_000, 10_000.04499, 10_000.04499),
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


def test_product_above_the_limit_is_not_scaled():
    with np.errstate(over="raise"):
        product = four_decimal_product(np.array([1e305]), 0.6)

    assert product.tolist() == [1e305 * 0.6]


def test_bill_estimate_keeps_the_unrounded_exempt_value():
    situation = {
        "people": {
            "claimant": {
                "age": 62,
                "assessed_property_value": 150_000.37,
                "real_estate_taxes": 7_536.67,
            }
        },
        "tax_units": {
            "claim": {
                "members": ["claimant"],
                "wa_pte_combined_disposable_income": 60_001,
            }
        },
        "households": {
            "home": {
                "members": ["claimant"],
                "state_code": "WA",
                "county": "KING_COUNTY_WA",
            }
        },
    }
    simulation = Simulation(situation=situation, default_input_period=2025)
    savings = simulation.calculate("wa_senior_disabled_property_tax_exemption", 2025)

    # $7,536.67 x (30% + 70% x 35%) = $4,107.48515.
    assert round(savings.item(), 2) == 4_107.49
