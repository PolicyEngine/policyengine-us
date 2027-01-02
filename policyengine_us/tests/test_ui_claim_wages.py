"""The base-period wages of an unemployment claim that runs past January 1."""

from types import SimpleNamespace

import numpy as np
import pytest
from policyengine_core.periods import period
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.model_api import USD, YEAR, Person, StateCode, Variable
from policyengine_us.variables.gov.states import (
    _ui_claim_wages,
    unemployment_insurance_benefit_year_start_day as start_days,
)

WAGES = "hi_ui_high_quarter_wages"


class hi_ui_high_quarter_wages(Variable):
    value_type = float
    entity = Person
    label = "Hawaii UI high-quarter wages, worked out by a reform"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.HI

    def formula_2026(person, period, parameters):
        return person("age", period) * 300


class computed_wages(Reform):
    def apply(self):
        self.update_variable(hi_ui_high_quarter_wages)


def claim(start_day, **wages):
    """A claim of five weeks in 2026 that was paid nothing before."""
    return {
        "people": {
            "claimant": {
                "age": {"2025": 40, "2026": 40},
                "hi_ui_base_period_wages": {"2025": 20_000},
                "hi_ui_quarters_with_wages": {"2025": 2},
                "weeks_unemployed": {"2025": 0, "2026": 5},
                "unemployment_insurance_benefit_year_start_day": {"2026": start_day},
                **{name: {"2025": amount} for name, amount in wages.items()},
            }
        },
        "households": {
            "household": {
                "members": ["claimant"],
                "state_code": {"2025": "HI", "2026": "HI"},
            }
        },
    }


@pytest.mark.parametrize("wages", [{}, {WAGES: 10_000}])
def test_a_reform_that_works_out_the_wages_decides_them(wages):
    simulation = Simulation(situation=claim(-4, **wages), reform=computed_wages)
    # 12,000 / 21 = 571.4, or 572. 4 x 572 = 2,288.
    assert simulation.calculate("hi_ui_weekly_benefit_amount", 2026)[0] == 572
    assert simulation.calculate("hi_ui", 2026)[0] == 2_288


def test_wages_that_only_grow_stay_as_they_were():
    simulation = Simulation(situation=claim(-4, **{WAGES: 10_000}))
    # 10,000 / 21 = 476.2, or 477.
    assert simulation.calculate(WAGES, 2026)[0] > 10_000
    assert simulation.calculate("hi_ui_weekly_benefit_amount", 2026)[0] == 477


def test_two_new_years_reader(monkeypatch):
    # Test the reader independently of income growth rates and benefit schedules.
    start = np.array([-367, -366, -1, 0])
    amounts = {2023: 100, 2024: 110, 2025: 120}
    formulas = {}
    entries = {}

    def person(name, when):
        if name == "unemployment_insurance_benefit_year_start_day":
            return start
        return entries.get(when.start.year, np.full(4, amounts[when.start.year]))

    variable = SimpleNamespace(get_formula=lambda when: formulas.get(when.start.year))
    person.simulation = SimpleNamespace(
        tax_benefit_system=SimpleNamespace(get_variable=lambda name: variable)
    )
    monkeypatch.setattr(
        _ui_claim_wages,
        "has_input_for_period",
        lambda simulation, name, when: when.start.year in entries,
    )
    read = _ui_claim_wages.claim_wages(person)
    # January 1, 2024 is day -366. Only -367 reaches 2023.
    np.testing.assert_array_equal(read(WAGES, period(2025)), [100, 110, 110, 120])

    # Kansas and Montana try alternative start days while keeping the claim's wages.
    def recalculate(reader, when, parameters):
        return _ui_claim_wages.claim_wages(reader)(WAGES, when)

    monkeypatch.setattr(
        start_days, "has_input_for_period", _ui_claim_wages.has_input_for_period
    )
    benefit = SimpleNamespace(get_formula=lambda when: recalculate, defined_for=None)
    person.simulation.tax_benefit_system.get_variable = lambda name: (
        variable if name == WAGES else benefit
    )
    result = start_days.with_start_days(
        person, period(2025), None, ["benefit"], np.zeros_like(start)
    )
    np.testing.assert_array_equal(result["benefit"], [100, 110, 110, 120])

    formulas[2024] = person
    np.testing.assert_array_equal(read(WAGES, period(2025)), [110, 110, 110, 120])
    formulas.clear()
    entries[2024] = np.array([0, 90, 80, 70])
    np.testing.assert_array_equal(read(WAGES, period(2025)), [0, 90, 80, 120])
    entries[2025] = np.array([60, 0, 40, 30])
    np.testing.assert_array_equal(read(WAGES, period(2025)), entries[2025])

    # No read before the first modeled year, even for an earlier start.
    amounts.update({2015: 50, 2016: 55})
    np.testing.assert_array_equal(read(WAGES, period(2016)), [50, 50, 50, 55])
    np.testing.assert_array_equal(read(WAGES, period(2015)), [50, 50, 50, 50])
