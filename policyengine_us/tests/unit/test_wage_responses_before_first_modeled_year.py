"""Wage and labor supply responses start with the first modeled year.

An earnings history also reads the wages of earlier years under a reform. The
payroll tax schedules and the elasticities have no value there.
"""

from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR

ALL_YEARS = "1990-01-01.2100-12-31"
COST_CHANGE = "employer_payroll_tax_fixed_employer_cost_change"
LABOR_SUPPLY = "labor_supply_behavioral_response"


def test_a_reform_moves_no_wages_before_the_first_modeled_year():
    reform = Reform.from_dict(
        {
            "gov.irs.payroll.social_security.rate.employer": {ALL_YEARS: 0.1},
            "gov.simulation.labor_supply_responses.elasticities.substitution.all": {
                ALL_YEARS: 0.25
            },
        },
        country_id="us",
    )
    early, first = str(FIRST_MODELED_YEAR - 1), str(FIRST_MODELED_YEAR)
    worker = {
        "age": {early: 39, first: 40},
        "employment_income_before_lsr": {early: 30_000, first: 40_000},
    }
    simulation = Simulation(situation={"people": {"worker": worker}}, reform=reform)
    assert simulation.calculate(COST_CHANGE, early)[0] == 0
    assert simulation.calculate(LABOR_SUPPLY, early)[0] == 0
    assert simulation.calculate("employment_income", early)[0] == 30_000
    # From the first modeled year on, the same reform lowers the wages.
    assert simulation.calculate(COST_CHANGE, first)[0] < 0
