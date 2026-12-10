import numpy as np
from policyengine_core.reforms import Reform

from policyengine_us import Simulation


def test_dc_tax_with_expired_auto_loan_interest_cap_removed():
    year = 2029
    filers = ("standard", "itemizer")
    people = {
        filer: {
            "age": {year: 40},
            "employment_income": {year: 60_000},
            "qualified_passenger_vehicle_loan_interest_person": {year: 5_000},
        }
        for filer in filers
    }
    people["itemizer"]["deductible_mortgage_interest"] = {year: 20_000}
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": {
                "standard": {
                    "members": ["standard"],
                    # Fix the standard deduction independently of CPI projections.
                    "dc_standard_deduction": {year: 16_050},
                },
                "itemizer": {"members": ["itemizer"]},
            },
            "households": {
                filer: {"members": [filer], "state_code": {year: "DC"}}
                for filer in filers
            },
        },
        reform=Reform.from_dict(
            {"gov.irs.deductions.auto_loan_interest.cap": {"2029-01-01": None}}
        ),
    )

    np.testing.assert_array_equal(
        simulation.calculate("tax_unit_itemizes", year), [False, True]
    )
    np.testing.assert_array_equal(
        simulation.calculate("dc_additional_deductions", year), [0, 0]
    )
    # Standard filer: $60,000 - $16,050 = $43,950 of taxable income.
    # Itemizer: $60,000 - $20,000 = $40,000 of taxable income.
    # Tax is $2,200 to $40,000, then 6.5% on the next $3,950.
    np.testing.assert_allclose(
        simulation.calculate("dc_income_tax_before_credits", year),
        [2_456.75, 2_200],
        rtol=0,
        atol=0.01,
    )
