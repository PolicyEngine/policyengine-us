"""The two entries of Oklahoma's faculty preceptor credit count in their own year."""

import pytest

from policyengine_us import Simulation

AWARDED = "ok_faculty_preceptor_credit_awarded"
CARRYOVER = "ok_faculty_preceptor_credit_carryover"


@pytest.mark.parametrize(
    "name, year, amount",
    [
        # Four nursing rotations: 3 x $165 + $340 = $835.
        (AWARDED, 2026, 835),
        # $835 less $300 used in 2026 leaves $535.
        (CARRYOVER, 2027, 535),
    ],
)
def test_entry_is_returned_with_and_without_a_period(name, year, amount):
    simulation = Simulation(
        situation={
            "people": {"preceptor": {"age": {year: 40}}},
            "tax_units": {"unit": {"members": ["preceptor"], name: {year: amount}}},
            "households": {
                "home": {"members": ["preceptor"], "state_code": {year: "OK"}}
            },
        },
        default_input_period=year,
        default_calculation_period=year,
    )
    assert simulation.calculate_output(name).tolist() == [amount]
    assert simulation.calculate_output(name, year).tolist() == [amount]
    # A month reports one twelfth of the year's amount.
    assert simulation.calculate_output(name, f"{year}-03")[0] == pytest.approx(
        amount / 12
    )
    assert simulation.calculate_output(name, year + 1).tolist() == [0]
