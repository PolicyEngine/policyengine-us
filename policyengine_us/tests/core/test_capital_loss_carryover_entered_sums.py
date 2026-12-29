"""A capital loss carryover sum entered as an input is filed as the person's
own carryover at construction and on later writes. At construction,
an explicit zero clears earlier carryovers unless split inputs are supplied.
YAML tests build Core simulations, so these API tests run through
``policyengine_us.Simulation``.

Invariants:

1. Uprating: a sum entered for 2024 grows to later years by the series its
   leaves follow, as it did when the sum was an uprated input, and gives the
   same results as entering the person's own carryover for 2024.
2. People: a sum entered for one person leaves another person's leaves for
   the same year alone.
3. Replacement: a nonzero sum entered for a person replaces the leaves entered
   for that person for the same year; a zero sum leaves them. It also replaces
   an estate or trust carryover that would uprate from an earlier year, and a
   zero sum entered for a later year stays zero.
4. Branches: every branch that exists when the simulation is built, as a
   reform's baseline does, gets the same filing, so a reform that changes
   nothing changes no result in a later year.
"""

from pathlib import Path

import numpy as np
import pytest
import yaml
from policyengine_core.parameters.operations.get_parameter import get_parameter

from policyengine_core.simulations import SimulationBuilder

from policyengine_us import Simulation
from policyengine_us.system import _file_capital_loss_carryover_sums, system
from policyengine_us.tools.per_capita_uprating import per_capita_path

BASE_YEAR, LATER_YEARS = 2024, (2025, 2026, 2030)
TERMS = {
    "long": per_capita_path("calibration.gov.irs.soi.long_term_capital_gains"),
    "short": per_capita_path("calibration.gov.irs.soi.short_term_capital_gains"),
}


def _growth(path, year):
    parameter = get_parameter(system.parameters, path)
    return parameter(f"{year}-01-01") / parameter(f"{BASE_YEAR}-01-01")


def _renter(carryovers: dict, year=BASE_YEAR) -> dict:
    """An Arizona renter aged 70 whose gains are net of the carryovers."""
    person = {
        "age": {year: 70},
        "rent": {year: 5_000},
        "long_term_capital_gains": {year: 1_000},
        "short_term_capital_gains": {year: -500},
    }
    person.update({name: {year: amount} for name, amount in carryovers.items()})
    return {
        "people": {"head": person},
        "tax_units": {"tax_unit": {"members": ["head"]}},
        "households": {"household": {"members": ["head"], "state_code": {year: "AZ"}}},
    }


def test_split_inputs_preserve_other_people_projected_carryovers():
    case = yaml.safe_load(
        Path(__file__).with_name("capital_loss_carryover_projection.yaml").read_text()
    )[0]
    year = case["period"]
    simulation = Simulation(situation=case["input"], default_input_period=year)
    for name, expected in case["output"].items():
        np.testing.assert_allclose(
            simulation.calculate(name, year),
            expected,
            rtol=0,
            atol=case["absolute_error_margin"],
            err_msg=name,
        )


@pytest.mark.parametrize("term", TERMS)
def test_entered_sum_uprates_as_its_own_leaf(term):
    sum_entered = Simulation(
        situation=_renter({f"{term}_term_capital_loss_carryover": 3_000})
    )
    own_entered = Simulation(
        situation=_renter({f"own_{term}_term_capital_loss_carryover": 3_000})
    )
    for year in LATER_YEARS:
        np.testing.assert_allclose(
            sum_entered.calculate(f"{term}_term_capital_loss_carryover", year),
            [3_000 * _growth(TERMS[term], year)],
            rtol=1e-6,
        )
        for name in [
            f"{term}_term_capital_loss_carryover",
            "az_property_tax_credit_capital_gains",
            "az_property_tax_credit",
            "capital_gains_28_percent_rate_gain",
            "income_tax",
        ]:
            np.testing.assert_array_equal(
                sum_entered.calculate(name, year),
                own_entered.calculate(name, year),
                err_msg=f"{name} {year}",
            )
    # The sum is no longer an input; the own leaf holds it.
    assert f"{term}_term_capital_loss_carryover" not in sum_entered.input_variables
    assert f"own_{term}_term_capital_loss_carryover" in sum_entered.input_variables


@pytest.mark.parametrize("term", TERMS)
def test_entered_sum_leaves_other_peoples_leaves(term):
    year = str(BASE_YEAR)
    simulation = Simulation(
        situation={
            "people": {
                "head": {
                    "age": {year: 40},
                    f"{term}_term_capital_loss_carryover": {year: 1_000},
                },
                "spouse": {
                    "age": {year: 40},
                    f"estate_or_trust_{term}_term_capital_loss_carryover": {
                        year: 2_000
                    },
                },
                "child": {
                    "age": {year: 10},
                    f"own_{term}_term_capital_loss_carryover": {year: 300},
                },
            }
        }
    )
    np.testing.assert_array_equal(
        simulation.calculate(f"{term}_term_capital_loss_carryover", year),
        [1_000, 2_000, 300],
    )


@pytest.mark.parametrize("term", TERMS)
def test_entered_sum_replaces_the_persons_leaves(term):
    year = str(BASE_YEAR)
    leaves = {
        f"own_{term}_term_capital_loss_carryover": {year: 1_000},
        f"estate_or_trust_{term}_term_capital_loss_carryover": {year: 500},
    }
    simulation = Simulation(
        situation={
            "people": {
                "replaced": {
                    "age": {year: 40},
                    f"{term}_term_capital_loss_carryover": {year: 4_000},
                    **leaves,
                },
                "kept": {
                    "age": {year: 40},
                    f"{term}_term_capital_loss_carryover": {year: 0},
                    **leaves,
                },
            }
        }
    )
    for name, expected in [
        (f"{term}_term_capital_loss_carryover", [4_000, 1_500]),
        (f"own_{term}_term_capital_loss_carryover", [4_000, 1_000]),
        (f"estate_or_trust_{term}_term_capital_loss_carryover", [0, 500]),
    ]:
        np.testing.assert_array_equal(
            simulation.calculate(name, year), expected, err_msg=name
        )


@pytest.mark.parametrize("term", TERMS)
def test_entered_sum_replaces_an_uprated_estate_carryover(term):
    simulation = Simulation(
        situation={
            "people": {
                "head": {
                    "age": {BASE_YEAR: 40},
                    f"estate_or_trust_{term}_term_capital_loss_carryover": {
                        BASE_YEAR: 500
                    },
                    f"{term}_term_capital_loss_carryover": {BASE_YEAR + 1: 3_000},
                },
            }
        }
    )
    np.testing.assert_array_equal(
        simulation.calculate(f"{term}_term_capital_loss_carryover", BASE_YEAR),
        [500],
    )
    np.testing.assert_array_equal(
        simulation.calculate(f"{term}_term_capital_loss_carryover", BASE_YEAR + 1),
        [3_000],
    )


@pytest.mark.parametrize("term", TERMS)
def test_entered_zero_sum_stays_zero_in_its_year(term):
    simulation = Simulation(
        situation={
            "people": {
                "head": {
                    "age": {BASE_YEAR: 40},
                    f"{term}_term_capital_loss_carryover": {
                        BASE_YEAR: 3_000,
                        BASE_YEAR + 1: 0,
                    },
                },
            }
        }
    )
    for year, expected in [(BASE_YEAR, 3_000), (BASE_YEAR + 1, 0), (2030, 0)]:
        np.testing.assert_array_equal(
            simulation.calculate(f"{term}_term_capital_loss_carryover", year),
            [expected],
            err_msg=str(year),
        )


@pytest.mark.parametrize("term", TERMS)
def test_entered_sum_distinguishes_omitted_values_from_zeros(term):
    total = f"{term}_term_capital_loss_carryover"
    estate = f"estate_or_trust_{total}"
    later = BASE_YEAR + 1
    simulation = Simulation(
        situation={
            "people": {
                "head": {total: {later: 0, BASE_YEAR: 3_000}},
                "spouse": {total: {BASE_YEAR: 500}},
                "beneficiary": {estate: {BASE_YEAR: 500}, total: {later: 0}},
            }
        }
    )
    np.testing.assert_array_equal(
        simulation.calculate(total, BASE_YEAR), [3_000, 500, 500]
    )
    # Only the spouse's 500 uprates. Both explicit zeros reset earlier inputs.
    np.testing.assert_allclose(
        simulation.calculate(total, later),
        [0, 500 * _growth(TERMS[term], later), 0],
        rtol=1e-6,
    )
    np.testing.assert_array_equal(simulation.calculate(estate, later), [0, 0, 0])


def test_carryover_axis_zero_counts_as_an_input():
    total = "long_term_capital_loss_carryover"
    later = BASE_YEAR + 1
    simulation = Simulation(
        situation={
            "people": {
                "head": {total: {BASE_YEAR: 3_000}},
                "spouse": {total: {BASE_YEAR: 500}},
            },
            "axes": [
                [{"name": total, "period": later, "count": 2, "min": 0, "max": 50}]
            ],
        }
    )
    projected = 500 * _growth(TERMS["long"], later)
    np.testing.assert_allclose(
        simulation.calculate(total, later), [0, projected, 50, projected], rtol=1e-6
    )


@pytest.mark.parametrize("term", TERMS)
def test_set_input_refiles_carryover_and_clears_cached_results(term):
    total = f"{term}_term_capital_loss_carryover"
    own = f"own_{total}"
    estate = f"estate_or_trust_{total}"
    later = BASE_YEAR + 1
    line_d = "az_property_tax_credit_capital_gains"
    simulation = Simulation(situation=_renter({estate: 500}))
    growth = _growth(TERMS[term], later)
    np.testing.assert_allclose(simulation.calculate(total, later), [500 * growth])
    np.testing.assert_array_equal(simulation.calculate(line_d, BASE_YEAR), [1_000])

    for amount in (3_000, 2_000, 0):
        simulation.set_input(total, BASE_YEAR, [amount])
        np.testing.assert_allclose(
            simulation.calculate(total, later), [amount * growth]
        )
        np.testing.assert_array_equal(simulation.calculate(own, BASE_YEAR), [amount])
        np.testing.assert_array_equal(simulation.calculate(estate, later), [0])
        # Schedule D net gains are 1,000 - 500. Line D adds the new memo.
        np.testing.assert_array_equal(
            simulation.calculate(line_d, BASE_YEAR), [500 + amount]
        )

    assert own in simulation.input_variables
    assert total not in simulation.input_variables


def test_filing_reaches_branches_that_exist_at_construction():
    """Core clones a reform's baseline branch before policyengine_us files the
    sums, so the step files every branch. Core's own builder does not file, so
    a branch made from its simulation exists before the step runs, as a
    reform's baseline does, without building a reformed system."""
    year = BASE_YEAR
    person = {
        "age": {year: 70},
        "employment_income_before_lsr": {year: 20_000},
        "long_term_capital_gains_before_response": {year: 1_000},
        "short_term_capital_gains": {year: -500},
        "collectibles_gain_or_loss": {year: 4_000},
        "long_term_capital_loss_carryover": {year: 3_000},
        "short_term_capital_loss_carryover": {year: 1_000},
    }
    simulation = SimulationBuilder().build_from_entities(
        system,
        {
            "people": {"head": person},
            "tax_units": {"tax_unit": {"members": ["head"]}},
            "households": {
                "household": {"members": ["head"], "state_code": {year: "AZ"}}
            },
        },
    )
    baseline = simulation.get_branch("baseline")
    _file_capital_loss_carryover_sums(simulation)
    for term, amount in [("long", 3_000), ("short", 1_000)]:
        for branch in [simulation, baseline]:
            np.testing.assert_allclose(
                branch.calculate(f"{term}_term_capital_loss_carryover", 2026),
                [amount * _growth(TERMS[term], 2026)],
                rtol=1e-6,
            )
    for name in [
        "az_property_tax_credit_capital_gains",
        "capital_gains_28_percent_rate_gain",
        "income_tax",
    ]:
        np.testing.assert_array_equal(
            baseline.calculate(name, 2026),
            simulation.calculate(name, 2026),
            err_msg=name,
        )
