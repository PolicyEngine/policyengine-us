"""Wages and other inputs entered through two different fields."""

import numpy as np
import pytest
from policyengine_core.country_template import entities as template_entities
from policyengine_core.errors import SituationParsingError
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from policyengine_core.variables import Variable

from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.system import system
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


def test_varying_one_households_wages_keeps_the_other_households_wages():
    simulation = Simulation(
        situation={
            "people": {
                "parent1": {"age": 35, "employment_income_before_lsr": 14_208},
                "child1": {"age": 8},
                "child2": {"age": 4},
                "parent2": {"age": 30},
                "child3": {"age": 5},
            },
            "tax_units": {
                "tax_unit1": {"members": ["parent1", "child1", "child2"]},
                "tax_unit2": {"members": ["parent2", "child3"]},
            },
            "spm_units": {
                "spm_unit1": {
                    "members": ["parent1", "child1", "child2"],
                    "is_tanf_enrolled": True,
                },
                "spm_unit2": {
                    "members": ["parent2", "child3"],
                    "is_tanf_enrolled": True,
                },
            },
            "households": {
                "household1": {
                    "members": ["parent1", "child1", "child2"],
                    "state_code": "MI",
                },
                "household2": {
                    "members": ["parent2", "child3"],
                    "state_code": "MI",
                },
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "period": 2025,
                        "index": 3,  # parent2
                        "min": 0,
                        "max": 6_000,
                        "count": 2,
                    }
                ]
            ],
        },
        default_input_period=2025,
    )

    benefits = simulation.calculate("mi_fip", "2025-01").reshape(2, 2)

    # The first household keeps its $1,184 a month, so it gets $583 - $492 = $91.
    # The second gets $478 with no wages and $478 - $150 = $328 with $500 a month.
    np.testing.assert_allclose(benefits, [[91, 478], [91, 328]], atol=0.01)


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
def test_each_person_keeps_the_amount_entered(public, pre_response):
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": {"2026": 40}, public: {"2026": 30}},
                "partner": {"age": {"2026": 40}, pre_response: {"2026": 20}},
            }
        }
    )

    for name in (public, pre_response):
        assert simulation.calculate(name, 2026).tolist() == [30, 20]


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize("public_first", [True, False])
def test_two_spellings_of_one_year_keep_both_amounts(
    public, pre_response, public_first
):
    people = [
        ("parent", {"age": {"2026": 40}, public: {"2026": 30}}),
        ("partner", {"age": {"2026": 40}, pre_response: {"year:2026": 20}}),
    ]
    expected = [30, 20]
    if not public_first:
        people.reverse()
        expected.reverse()

    simulation = Simulation(situation={"people": dict(people)})

    for name in (public, pre_response):
        assert simulation.calculate(name, 2026).tolist() == expected


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize("varied", ["public", "pre_response"])
def test_varying_either_name_replaces_the_fixed_amount(public, pre_response, varied):
    simulation = Simulation(
        situation={
            "people": {"parent": {"age": {"2026": 40}, public: {"2026": 30}}},
            "axes": [
                [
                    {
                        "name": public if varied == "public" else pre_response,
                        "period": "2026",
                        "min": 10,
                        "max": 20,
                        "count": 2,
                    }
                ]
            ],
        }
    )

    for name in (public, pre_response):
        assert simulation.calculate(name, 2026).tolist() == [10, 20]


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize(
    "entry",
    [
        {"2026": [30, 20]},
        {"year:2026": np.array([30, 20])},
        {"2025": [5, 6], "2026": [30, 20]},
        {"2026": [30, 20], "year:2026:2": [70, 80]},
        {"year:2026:2": [70, 80], "2026": [30, 20]},
    ],
)
def test_flat_input_gives_the_same_amounts_under_either_name(
    public, pre_response, entry
):
    for name in (public, pre_response):
        simulation = SimulationBuilder().build_from_variables(system, {name: entry})

        for read in (public, pre_response):
            assert simulation.calculate(read, 2026).tolist() == [30, 20]


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize("public_first", [True, False])
def test_flat_input_uses_the_public_amount_for_the_same_year(
    public, pre_response, public_first
):
    entries = [
        (public, {"2026": [0, 20]}),
        (pre_response, {"2025": [5, 6], "year:2026": [30, 40]}),
    ]
    if not public_first:
        entries.reverse()

    simulation = SimulationBuilder().build_from_variables(system, dict(entries))

    for name in (public, pre_response):
        assert simulation.calculate(name, 2025).tolist() == [5, 6]
        assert simulation.calculate(name, 2026).tolist() == [0, 20]


def test_flat_input_leaves_the_caller_s_inputs_alone():
    entered = {"employment_income": {"2026": [30, 20]}}

    SimulationBuilder().build_from_variables(system, entered)

    assert entered == {"employment_income": {"2026": [30, 20]}}


def test_adding_an_age_does_not_count_a_wage_response_twice():
    simulation = SimulationBuilder().build_from_variables(
        system,
        {
            "employment_income": {"2026": [12_000]},
            "employment_income_behavioral_response": {"2026": [500]},
        },
    )
    assert simulation.calculate("employment_income", 2026).tolist() == [12_500]

    SimulationBuilder().build_from_variables(
        system, {"age": {"2026": [40]}}, simulation
    )

    before_response = simulation.calculate("employment_income_before_lsr", 2026)
    assert before_response.tolist() == [12_000]
    assert simulation.calculate("employment_income", 2026).tolist() == [12_500]


@pytest.mark.parametrize("by_person", [True, False])
def test_new_wages_replace_the_calculated_ones(by_person):
    def wages(amounts):
        if by_person:
            return {"people": {"parent": {"employment_income": amounts}}}
        return {"employment_income": {year: [x] for year, x in amounts.items()}}

    simulation = SimulationBuilder().build_from_dict(
        system, wages({"2025": 10_000, "2026": 12_000})
    )
    for year in (2025, 2026):
        simulation.calculate("employment_income", year)

    SimulationBuilder().build_from_dict(system, wages({"2026": 9_000}), simulation)

    for name in ("employment_income", "employment_income_before_lsr"):
        assert simulation.calculate(name, 2025).tolist() == [10_000]
        assert simulation.calculate(name, 2026).tolist() == [9_000]


def test_neutralizing_one_input_still_enters_the_others():
    class no_hours(Reform):
        def apply(self):
            self.neutralize_variable("weekly_hours_worked")

    reformed = no_hours(CountryTaxBenefitSystem())
    entered = {"employment_income": 30, "weekly_hours_worked": 20}
    flat = {name: {"2026": [amount]} for name, amount in entered.items()}
    person = {name: {"2026": amount} for name, amount in entered.items()}

    with pytest.warns(Warning, match="weekly_hours_worked, as it has been neutralized"):
        simulations = [
            SimulationBuilder().build_from_dict(reformed, inputs)
            for inputs in (flat, {"people": {"parent": person}})
        ]

    for simulation in simulations:
        wages = simulation.calculate("employment_income_before_lsr", 2026)
        assert wages.tolist() == [30]
        assert simulation.calculate("weekly_hours_worked", 2026).tolist() == [0]
        assert simulation.calculate(
            "weekly_hours_worked_before_lsr", 2026
        ).tolist() == [0]


def test_another_countrys_inputs_stay_where_they_were_entered():
    def yearly(name, **attributes):
        return type(
            name,
            (Variable,),
            {
                "value_type": float,
                "entity": template_entities.Person,
                "definition_period": "year",
                "label": name,
                **attributes,
            },
        )

    other = TaxBenefitSystem(template_entities.entities)
    other.add_variable(yearly("employment_income_before_lsr"))
    other.add_variable(
        yearly("employment_income", adds=["employment_income_before_lsr"])
    )

    simulation = SimulationBuilder().build_from_variables(
        other, {"employment_income": {"2026": [30]}}
    )

    holder = simulation.get_holder("employment_income")
    assert [str(period) for period in holder.get_known_periods()] == ["2026"]
    assert not simulation.get_holder("employment_income_before_lsr").get_known_periods()


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize(
    "entry",
    [
        {"2026": "many"},
        {"ETERNITY": 30},
        {"soon": None, "2026": 30},
    ],
)
def test_an_error_names_the_input_that_was_entered(public, pre_response, entry):
    with pytest.raises(SituationParsingError) as error:
        Simulation(
            situation={"people": {"parent": {"age": {"2026": 40}, public: entry}}}
        )

    assert public in str(error.value)
    assert pre_response not in str(error.value)


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize("entry", [{"2026": [30, np.nan]}, {"2026": None}])
def test_a_flat_error_names_the_input_that_was_entered(public, pre_response, entry):
    with pytest.raises(ValueError, match=f'"{public}"'):
        SimulationBuilder().build_from_variables(system, {public: entry})
