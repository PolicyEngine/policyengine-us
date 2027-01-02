"""New Mexico Works' child care deduction leaves other states' programs alone."""

import pytest

from policyengine_us import Simulation

YEAR = 2025
MONTH = "2025-09"


def family(**entries):
    return {
        "people": {
            "parent": {"age": {YEAR: 30}, "employment_income": {YEAR: 12_000}},
            "child": {
                "age": {YEAR: 4},
                "pre_subsidy_childcare_expenses": {YEAR: 1_200},
            },
        },
        "spm_units": {
            "spm_unit": {
                "members": ["parent", "child"],
                "childcare_expenses": {YEAR: 1_200},
                **{name: {YEAR: amount} for name, amount in entries.items()},
            }
        },
        "households": {
            "household": {
                "members": ["parent", "child"],
                "state_code": {YEAR: "NM"},
            }
        },
    }


def calculated(simulation, name):
    return bool(simulation.get_holder(name).get_known_periods())


def test_only_new_mexicos_program_is_worked_out():
    simulation = Simulation(situation=family())
    deduction = simulation.calculate("nm_works_childcare_deduction", MONTH)
    # One child's bill of $1,200 / 12 = $100 a month is below the $175 limit.
    assert deduction[0] == pytest.approx(100)
    assert calculated(simulation, "nm_child_care_subsidies")
    assert not calculated(simulation, "child_care_subsidies")
    assert not calculated(simulation, "tx_child_care_subsidies")


def test_an_entered_total_is_read():
    simulation = Simulation(situation=family(child_care_subsidies=0))
    deduction = simulation.calculate("nm_works_childcare_deduction", MONTH)
    assert deduction[0] == pytest.approx(100)
    assert not calculated(simulation, "nm_child_care_subsidies")
