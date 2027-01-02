"""Income totals that a chart or a later array sets count for the PA rebate."""

import numpy as np

from policyengine_us import Simulation

YEAR = 2026
INCOME = "pa_property_tax_or_rent_rebate_income"
REBATE = "pa_property_tax_or_rent_rebate"


def _situation(**renters):
    return {
        "people": {
            name: {
                "age": {YEAR: 68},
                "rent": {YEAR: 6_000},
                "employment_income": {YEAR: 43_000},
                **{key: {YEAR: value} for key, value in entries.items()},
            }
            for name, entries in renters.items()
        },
        "tax_units": {name: {"members": [name]} for name in renters},
        "marital_units": {name: {"members": [name]} for name in renters},
        "households": {
            name: {"members": [name], "state_code": {YEAR: "PA"}} for name in renters
        },
    }


def _check(simulation, incomes, rebates):
    np.testing.assert_allclose(simulation.calculate(INCOME, YEAR), incomes)
    np.testing.assert_allclose(simulation.calculate(REBATE, YEAR), rebates)


def test_a_chart_over_gross_income_replaces_the_wages():
    situation = _situation(renter={})
    axis = {"name": "irs_gross_income", "count": 3, "min": 0, "max": 60_000}
    situation["axes"] = [[{**axis, "period": YEAR}]]
    _check(Simulation(situation=situation), [0, 30_000, 60_000], [1_000, 380, 0])


def test_a_chart_over_gross_income_counts_beside_an_entry():
    situation = _situation(enters={"irs_gross_income": 12_000}, chart={})
    axis = {"name": "irs_gross_income", "index": 1, "count": 2}
    situation["axes"] = [[{**axis, "min": 30_000, "max": 60_000, "period": YEAR}]]
    _check(
        Simulation(situation=situation),
        [12_000, 30_000, 12_000, 60_000],
        [770, 380, 770, 0],
    )


def test_gross_income_set_later_replaces_every_entry():
    situation = _situation(enters={"irs_gross_income": 30_000}, blank={})
    simulation = Simulation(situation=situation)
    simulation.set_input("irs_gross_income", YEAR, np.array([12_000.0, 0.0]))
    _check(simulation, [12_000, 0], [770, 1_000])
