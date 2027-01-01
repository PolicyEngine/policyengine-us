"""The base-period wages of an unemployment claim that runs past January 1."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.model_api import USD, YEAR, Person, StateCode, Variable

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
