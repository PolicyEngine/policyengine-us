"""A later dependency array answers for every person, including explicit false."""

import numpy as np

from policyengine_us import Simulation


def _simulation(family):
    people = {"other": {"age": 45, "is_tax_unit_dependent": False}, **family}
    groups = {"other": ["other"], "family": list(family)}
    return Simulation(
        situation={
            "people": {
                name: {key: {"2026": value} for key, value in facts.items()}
                for name, facts in people.items()
            },
            "marital_units": {name: {"members": [name]} for name in people},
            "tax_units": {
                "other": {"members": groups["other"]},
                "family": {
                    "members": groups["family"],
                    "state_and_local_sales_or_income_tax": {"2026": 1_600},
                },
            },
            "households": {
                key: {"members": names, "state_name": {"2026": "TX"}}
                for key, names in groups.items()
            },
        }
    )


def test_later_array_keeps_teen_filers_payments():
    def teen_return(tax):
        simulation = _simulation(
            {
                "teen": {
                    "age": 17,
                    "employment_income": 150_000,
                    "charitable_cash_donations": 30_000,
                    "real_estate_taxes": tax,
                },
                "older": {"age": 63},
                "younger": {"age": 9},
            }
        )
        simulation.set_input(
            "is_tax_unit_dependent", 2026, np.array([False, False, True, True])
        )
        return simulation

    paid = teen_return(7_000)
    assert paid.calculate("charitable_deduction", 2026)[1] == 29_250
    baseline = teen_return(0).calculate("salt", 2026)[1]
    assert paid.calculate("salt", 2026)[1] - baseline == 7_000


def test_later_all_false_array_counts_both_gifts():
    family = {
        "parent": {
            "age": 44,
            "employment_income": 122_917,
            "charitable_cash_donations": 30_306,
        },
        "child": {"age": 18, "charitable_cash_donations": 2_938},
    }
    deduction = "charitable_deduction_before_floor"
    assert _simulation(family).calculate(deduction, 2026)[1] == 30_306
    simulation = _simulation(family)
    simulation.set_input("is_tax_unit_dependent", 2026, np.zeros(3, dtype=bool))
    assert simulation.calculate(deduction, 2026)[1] == 33_244
