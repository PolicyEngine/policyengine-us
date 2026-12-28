"""Marginal tax rates must match separate simulations of the same household.

Each rate raises one adult's earnings by $1,000 in a branch, a copy of the
simulation that keeps its inputs and recalculates everything else. The branch
must agree with a separate simulation of the household given the higher
earnings. ``Simulation`` and ``Microsimulation`` store ``employment_income``
and similar inputs under other names (``employment_income_before_lsr`` ...), so
the branch has to keep the stored inputs, and to raise them: programs such as
TANF read the stored earnings instead of the total.

These tests use the Python classes because the YAML test runner does not move
inputs to their stored names.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.reforms import Reform

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data.dataset_schema import USSingleYearDataset

YEAR = 2027
RAISE = 1_000
RATE_TOLERANCE = 1e-3
ALL_YEARS = "2020-01-01.2100-12-31"

NET_INCOME_BY_RATE = {
    "marginal_tax_rate": "household_net_income",
    "marginal_tax_rate_including_health_benefits": (
        "household_net_income_including_health_benefits"
    ),
}
TAX_BY_RATE = {
    "federal_marginal_tax_rate": "income_tax",
    "state_marginal_tax_rate": "state_income_tax",
    "fica_marginal_tax_rate": "employee_payroll_tax",
}

# Each household is a state, its only adult's inputs and its children's ages.
OHIO_PARENT = ("OH", {"age": 35, "employment_income": 28_000}, [8])
NEW_YORK_TANF_PARENT = ("NY", {"age": 35, "employment_income": 9_000}, [8])
TEXAS_GAINS_FILER = (
    "TX",
    {
        "age": 45,
        "employment_income": 120_000,
        "long_term_capital_gains": 15_000,
    },
    [],
)
CALIFORNIA_BUSINESS_OWNER = (
    "CA",
    {
        "age": 45,
        "employment_income": 30_000,
        "self_employment_income": 20_000,
        "sstb_self_employment_income": 10_000,
        "weekly_hours_worked": 40,
    },
    [],
)
HOUSEHOLDS = [
    OHIO_PARENT,
    NEW_YORK_TANF_PARENT,
    TEXAS_GAINS_FILER,
    CALIFORNIA_BUSINESS_OWNER,
]
EARNINGS = (
    "employment_income",
    "self_employment_income",
    "sstb_self_employment_income",
)


def with_raise(household):
    """The household with $1,000 more earnings, split like its current mix."""
    state, adult, child_ages = household
    total = sum(adult.get(source, 0) for source in EARNINGS)
    raised_earnings = {
        source: adult[source] + RAISE * adult[source] / total
        for source in EARNINGS
        if source in adult
    }
    return state, {**adult, **raised_earnings}, child_ages


def situation(households, state_variable="state_code"):
    """One situation holding several independent single-adult households."""
    result = {
        group: {}
        for group in (
            "people",
            "tax_units",
            "families",
            "spm_units",
            "marital_units",
            "households",
        )
    }
    for index, (state, adult, child_ages) in enumerate(households):
        people = {f"adult_{index}": adult}
        for child_index, age in enumerate(child_ages):
            people[f"child_{index}_{child_index}"] = {"age": age}
        for name, inputs in people.items():
            result["people"][name] = {
                variable: {YEAR: value} for variable, value in inputs.items()
            }
            result["marital_units"][f"marital_unit_of_{name}"] = {"members": [name]}
        members = list(people)
        for group in ("tax_units", "families", "spm_units"):
            result[group][f"{group}_{index}"] = {"members": members}
        result["households"][f"household_{index}"] = {
            "members": members,
            state_variable: {YEAR: state},
        }
    return result


def adult_positions(households):
    """Where each household's adult is among all people."""
    sizes = [1 + len(child_ages) for _, _, child_ages in households]
    return np.cumsum([0, *sizes[:-1]])


def separately_simulated_rates(simulation, raised):
    """Each adult's rates, from two simulations that differ by the raise."""

    def change_per_dollar(variable):
        difference = raised.calculate(variable, YEAR) - simulation.calculate(
            variable, YEAR
        )
        return np.asarray(difference) / RAISE

    return {
        **{
            rate: 1 - change_per_dollar(net_income)
            for rate, net_income in NET_INCOME_BY_RATE.items()
        },
        **{rate: change_per_dollar(tax) for rate, tax in TAX_BY_RATE.items()},
    }


def test_rates_match_separate_simulations():
    simulation = Simulation(situation=situation(HOUSEHOLDS))
    raised = Simulation(
        situation=situation([with_raise(household) for household in HOUSEHOLDS])
    )
    adults = adult_positions(HOUSEHOLDS)
    expected = separately_simulated_rates(simulation, raised)

    rates = {rate: np.asarray(simulation.calculate(rate, YEAR)) for rate in expected}

    for rate, values in rates.items():
        np.testing.assert_allclose(
            values[adults], expected[rate], atol=RATE_TOLERANCE, err_msg=rate
        )
        assert not np.delete(values, adults).any(), f"{rate} is zero for children"
    # The Texas filer pays 22% income tax and 7.65% payroll tax on the raise.
    texas_adult = adults[HOUSEHOLDS.index(TEXAS_GAINS_FILER)]
    assert rates["marginal_tax_rate"][texas_adult] == pytest.approx(
        0.2965, abs=RATE_TOLERANCE
    )
    assert rates["federal_marginal_tax_rate"][texas_adult] == pytest.approx(
        0.22, abs=RATE_TOLERANCE
    )


def test_simulation_lists_the_inputs_it_stores():
    simulation = Simulation(
        situation=situation([CALIFORNIA_BUSINESS_OWNER], "state_code_str")
    )
    storing_values = {
        variable
        for variable in simulation.tax_benefit_system.variables
        if simulation.get_holder(variable).get_known_periods()
    }

    assert set(simulation.input_variables) == storing_values
    assert {
        "employment_income_before_lsr",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
        "weekly_hours_worked_before_lsr",
        "state_code",
    } <= storing_values


def test_household_given_only_a_state_code_string_keeps_its_state():
    by_code = Simulation(situation=situation([OHIO_PARENT]))
    by_string = Simulation(situation=situation([OHIO_PARENT], "state_code_str"))

    assert by_string.calculate("marginal_tax_rate", YEAR)[0] == pytest.approx(
        by_code.calculate("marginal_tax_rate", YEAR)[0], abs=RATE_TOLERANCE
    )


def test_total_set_after_construction_is_raised():
    """A total the caller sets directly is the input, so the rate raises it."""
    state, adult, child_ages = TEXAS_GAINS_FILER
    simulation = Simulation(
        situation=situation([(state, {"age": adult["age"]}, child_ages)])
    )
    simulation.set_input("employment_income", YEAR, [120_000])

    assert simulation.calculate("marginal_tax_rate", YEAR)[0] == pytest.approx(
        0.2965, abs=RATE_TOLERANCE
    )
    assert simulation.calculate("employment_income", YEAR)[0] == 120_000


def new_york_dataset(earnings):
    """The New York parent and child, as a dataset."""
    return USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2],
                "person_household_id": [1, 1],
                "person_tax_unit_id": [1, 1],
                "person_spm_unit_id": [1, 1],
                "person_family_id": [1, 1],
                "person_marital_unit_id": [1, 2],
                "age": [35.0, 8.0],
                "employment_income": [float(earnings), 0.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "state_fips": np.asarray([36], dtype="int64"),
                "household_weight": [1.0],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        family=pd.DataFrame({"family_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        time_period=YEAR,
    )


def test_microsimulation_rate_includes_the_tanf_reduction():
    simulation = Microsimulation(dataset=new_york_dataset(9_000))
    raised = Microsimulation(dataset=new_york_dataset(10_000))
    tanf = simulation.calculate("tanf", YEAR).values[0]
    raised_tanf = raised.calculate("tanf", YEAR).values[0]
    assert 0 < raised_tanf < tanf
    net_income = simulation.calculate("household_net_income", YEAR).values[0]
    raised_net_income = raised.calculate("household_net_income", YEAR).values[0]

    rate = simulation.calculate("marginal_tax_rate", YEAR).values[0]

    assert rate == pytest.approx(
        1 - (raised_net_income - net_income) / RAISE, abs=RATE_TOLERANCE
    )


def test_rates_hold_labor_supply_responses():
    """A raise must not change the response to the reform being simulated.

    The reform raises this Texas worker's 22% tax rate to 32%, which reduces
    their earnings. Recalculating that response on higher earnings would turn
    the $1,000 raise into a smaller one.
    """
    reform = Reform.from_dict(
        {
            "gov.irs.income.bracket.rates.3": {ALL_YEARS: 0.32},
            "gov.simulation.labor_supply_responses.elasticities.income": {
                ALL_YEARS: -0.05
            },
            "gov.simulation.labor_supply_responses.elasticities.substitution.all": {
                ALL_YEARS: 0.25
            },
        },
        country_id="us",
    )
    worker = ("TX", {"age": 40, "employment_income": 80_000}, [])
    simulation = Simulation(situation=situation([worker]), reform=reform)
    response = simulation.calculate("employment_income_behavioral_response", YEAR)[0]
    assert response < -100

    # 32% income tax and 7.65% payroll tax on the raise.
    assert simulation.calculate("marginal_tax_rate", YEAR)[0] == pytest.approx(
        0.3965, abs=RATE_TOLERANCE
    )
    assert simulation.calculate("employment_income", YEAR)[0] == pytest.approx(
        80_000 + response, abs=0.01
    )
    baseline = simulation.get_branch("baseline")
    assert "employment_income_before_lsr" in baseline.input_variables
