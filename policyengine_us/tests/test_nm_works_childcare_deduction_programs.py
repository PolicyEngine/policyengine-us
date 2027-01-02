"""New Mexico Works' child care deduction leaves other states' programs alone."""

import pytest
from policyengine_core.periods import ETERNITY

from policyengine_us import Simulation
from policyengine_us.model_api import Reform, SPMUnit, Variable
from policyengine_us.model_api import YEAR as ANNUAL

YEAR = 2025
MONTH = "2025-09"


class child_care_subsidies(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = ANNUAL
    label = "Child care subsidies"

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(0.0)


class no_national_total(Reform):
    def apply(self):
        self.replace_variable(child_care_subsidies)


class total_for_all_time(Reform):
    def apply(self):
        class child_care_subsidies(Variable):
            value_type = float
            entity = SPMUnit
            definition_period = ETERNITY
            label = "Child care subsidies"

        self.replace_variable(child_care_subsidies)


class tx_child_care_subsidies(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = ANNUAL
    label = "Texas child care subsidies"

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(600.0)


class texas_pays_everywhere(Reform):
    def apply(self):
        self.replace_variable(tx_child_care_subsidies)


def two_families(neighbor=None, **entries):
    """A family with one bill of $1,200, beside one that enters what it pays.

    The neighbor's entries leave the first family's net expenses blank, so the
    deduction takes the subsidy off the bill itself.
    """
    first = ["parent", "child"]
    second = ["neighbor", "neighbor_child"]
    return {
        "people": {
            "parent": {"age": {YEAR: 30}, "employment_income": {YEAR: 12_000}},
            "child": {"age": {YEAR: 4}},
            "neighbor": {"age": {YEAR: 30}, "employment_income": {YEAR: 12_000}},
            "neighbor_child": {
                "age": {YEAR: 4},
                "pre_subsidy_childcare_expenses": {YEAR: 1_200},
            },
        },
        "tax_units": {"a": {"members": first}, "b": {"members": second}},
        "spm_units": {
            "a": {
                "members": first,
                "spm_unit_pre_subsidy_childcare_expenses": {YEAR: 1_200},
                **{name: {YEAR: amount} for name, amount in entries.items()},
            },
            "b": {
                "members": second,
                "childcare_expenses": {YEAR: 1_200},
                **{name: {YEAR: amount} for name, amount in (neighbor or {}).items()},
            },
        },
        "households": {
            "a": {"members": first, "state_code": {YEAR: "NM"}},
            "b": {"members": second, "state_code": {YEAR: "NM"}},
        },
    }


def calculated(simulation, name):
    return bool(simulation.get_holder(name).get_known_periods())


def test_only_new_mexicos_program_is_worked_out():
    simulation = Simulation(situation=two_families())
    simulation.calculate("nm_works_childcare_deduction", MONTH)
    assert calculated(simulation, "nm_child_care_subsidies")
    assert not calculated(simulation, "child_care_subsidies")
    listed = simulation.tax_benefit_system.parameters(
        f"{YEAR}-01-01"
    ).gov.hhs.ccdf.child_care_subsidy_programs
    others = [name for name in listed if name != "nm_child_care_subsidies"]
    assert len(others) > 40
    assert not [name for name in others if calculated(simulation, name)]


@pytest.mark.parametrize(
    "entries, reform, expected",
    [
        # ($1,200 - $600) / 12 = $50 a month, below the limit of $175.
        ({"nm_child_care_subsidies": 600}, None, 50),
        ({"child_care_subsidies": 600}, None, 50),
        # An entry for another state's program counts in the total.
        ({"nm_child_care_subsidies": 0, "tx_child_care_subsidies": 600}, None, 50),
        # A reform whose total pays nothing leaves $1,200 / 12 = $100.
        ({"nm_child_care_subsidies": 600}, no_national_total, 100),
        ({"nm_child_care_subsidies": 600}, total_for_all_time, 100),
        # A reform can let another state's program pay the family.
        ({"nm_child_care_subsidies": 0}, texas_pays_everywhere, 50),
        # A neighbor's entry leaves a total of zero for this family.
        (
            {
                "nm_child_care_subsidies": 600,
                "neighbor": {"child_care_subsidies": 0},
            },
            None,
            100,
        ),
    ],
)
def test_the_deduction_matches_the_total(entries, reform, expected):
    simulation = Simulation(situation=two_families(**entries), reform=reform)
    deduction = simulation.calculate("nm_works_childcare_deduction", MONTH)
    assert deduction[0] == pytest.approx(expected)
