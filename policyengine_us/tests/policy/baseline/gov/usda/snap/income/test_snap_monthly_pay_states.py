"""SNAP has an amount in every state when pay is entered month by month."""

import numpy as np
import pytest

from policyengine_us import Simulation

STATES = (
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS "
    "MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY"
).split()


@pytest.mark.parametrize("year", [2023, 2027])
def test_monthly_pay_gives_an_amount_in_every_state(year):
    wages = {
        f"{year}-{month:02d}": 2_400 if month < 7 else 1_700 for month in range(1, 13)
    }
    people, units = {}, {}
    for state in STATES:
        people[f"{state} parent"] = {
            "age": {year: 34},
            "employment_income": {year: sum(wages.values())},
            "monthly_employment_income": wages,
        }
        people[f"{state} child"] = {"age": {year: 8}}
        units[state] = {"members": [f"{state} parent", f"{state} child"]}
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": units,
            "spm_units": units,
            "households": {
                state: {**unit, "state_code": {year: state}}
                for state, unit in units.items()
            },
        }
    )
    snap = simulation.calculate("snap", year)
    assert len(snap) == len(STATES)
    assert np.isfinite(snap).all()
