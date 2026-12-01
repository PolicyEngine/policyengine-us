"""Check the July boundaries of Georgia's school meal copay modeling window."""

import pytest
from policyengine_core.parameters.operations.get_parameter import get_parameter

from policyengine_us import Simulation


@pytest.fixture(scope="module")
def school_meal_system():
    return Simulation.default_tax_benefit_system_instance


@pytest.mark.parametrize(
    "date, expected",
    (
        ("2023-06-30", False),
        ("2023-07-01", False),
        ("2024-06-30", False),
        ("2024-07-01", True),
        ("2025-06-30", True),
        ("2025-07-01", True),
        ("2026-06-30", True),
        ("2026-07-01", True),
        ("2027-06-30", True),
        ("2027-07-01", False),
    ),
)
def test_fiscal_funding_boundaries(school_meal_system, date, expected):
    parameter = get_parameter(
        school_meal_system.parameters,
        "gov.usda.school_meals.ga_reduced_price_copay_available",
    )
    assert bool(parameter(date)) == expected
