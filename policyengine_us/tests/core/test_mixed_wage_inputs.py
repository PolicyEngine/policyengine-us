"""Wages and other inputs entered through two different fields."""

import numpy as np
import pytest
from policyengine_core.entities import build_entity
from policyengine_core.errors import SituationParsingError
from policyengine_core.periods import period
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from policyengine_core.variables import Variable
from policyengine_us import Simulation
from policyengine_us.system import _enter_flat_inputs_before_response, system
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


def test_two_public_wage_rows_with_different_year_spellings():
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"employment_income": {"2026": "6000 * 2"}},
                "partner": {"employment_income": {"year:2026": 9_000}},
            }
        }
    )
    assert simulation.calculate("employment_income", 2026).tolist() == [12_000, 9_000]
    assert simulation.calculate("tanf_gross_earned_income", "2026-01").tolist() == [
        1_000,
        750,
    ]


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
        {"year:2026:1": [30, 20]},
    ],
)
def test_flat_input_gives_the_same_amounts_under_either_name(
    public, pre_response, entry
):
    for name in (public, pre_response):
        simulation = SimulationBuilder().build_from_variables(system, {name: entry})

        for read in (public, pre_response):
            assert simulation.calculate(read, 2026).tolist() == [30, 20]


@pytest.mark.parametrize("by_person", [True, False])
@pytest.mark.parametrize("long_period_first", [True, False])
def test_a_two_year_entry_keeps_both_wage_periods_on_the_public_name(
    by_person, long_period_first
):
    periods = [("year:2026:2", 30_000), ("2026", 12_000)]
    if not long_period_first:
        periods.reverse()
    if by_person:
        inputs = {"people": {"parent": {"employment_income": dict(periods)}}}
    else:
        inputs = {"employment_income": {key: [value] for key, value in periods}}

    simulation = SimulationBuilder().build_from_dict(system, inputs)

    for date, value in periods:
        assert simulation.calculate("employment_income", date).tolist() == [value]
    assert simulation.calculate("employment_income_before_lsr", 2026).tolist() == [0]


@pytest.mark.parametrize("public, pre_response", PRE_RESPONSE_INPUTS.items())
@pytest.mark.parametrize("public_first", [True, False])
def test_flat_input_keeps_both_names_separate(public, pre_response, public_first):
    entries = [
        (public, {"2026": [0, 20]}),
        (pre_response, {"2025": [5, 6], "year:2026": [30, 40]}),
    ]
    if not public_first:
        entries.reverse()

    simulation = SimulationBuilder().build_from_variables(system, dict(entries))

    for name in (public, pre_response):
        assert simulation.calculate(name, 2025).tolist() == [5, 6]
    assert simulation.calculate(public, 2026).tolist() == [0, 20]
    assert simulation.calculate(pre_response, 2026).tolist() == [30, 40]


@pytest.mark.parametrize("first", ["age", "employment_income_before_lsr"])
def test_flat_input_length_error_names_the_public_field(first):
    builder = SimulationBuilder()
    builder.set_default_period("2026")
    with pytest.raises(ValueError, match='"employment_income".*length is 1'):
        builder.build_from_variables(
            system, {first: [40, 42], "employment_income": [12_000]}
        )


def test_a_twelve_month_flat_input_keeps_cores_consistency_check():
    with pytest.raises(
        ValueError, match="Inconsistent input: variable employment_income "
    ):
        SimulationBuilder().build_from_variables(
            system,
            {"employment_income": {"2026-01": [500], "month:2026-01:12": [12_000]}},
        )


def test_flat_rename_preserves_position_and_the_original_period_mapping():
    wages = {"year:2026:1": np.array([30, 20]), "2025": [10, 15]}
    entered = {"age": [40, 42], "employment_income": wages, "rent": [0, 0]}

    renamed = _enter_flat_inputs_before_response(entered, "2026", system)

    assert list(entered) == ["age", "employment_income", "rent"]
    assert list(renamed) == ["age", "employment_income_before_lsr", "rent"]
    assert renamed["employment_income_before_lsr"] is wages
    assert list(wages) == ["year:2026:1", "2025"]


def test_a_stored_period_only_blocks_its_own_pair():
    simulation = SimulationBuilder().build_from_variables(
        system, {"employment_income_before_lsr": {"2025": [10_000]}}
    )
    SimulationBuilder().build_from_variables(
        system,
        {"employment_income": {"2026": [9_000]}, "weekly_hours_worked": {"2026": [20]}},
        simulation,
    )

    assert simulation.calculate("employment_income", 2026).tolist() == [9_000]
    assert simulation.get_known_periods("employment_income_before_lsr") == [
        period("2025")
    ]
    assert simulation.calculate("weekly_hours_worked_before_lsr", 2026).tolist() == [20]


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
@pytest.mark.parametrize("calculate_first", [True, False])
def test_updating_public_wages_leaves_existing_base_wages_alone(
    by_person, calculate_first
):
    def wages(amounts):
        if by_person:
            return {"people": {"parent": {"employment_income": amounts}}}
        return {"employment_income": {year: [x] for year, x in amounts.items()}}

    simulation = SimulationBuilder().build_from_dict(
        system, wages({"2025": 10_000, "2026": 12_000})
    )
    if calculate_first:
        for year in (2025, 2026):
            simulation.calculate("employment_income", year)

    SimulationBuilder().build_from_dict(system, wages({"2026": 9_000}), simulation)

    for name in ("employment_income", "employment_income_before_lsr"):
        assert simulation.calculate(name, 2025).tolist() == [10_000]
    assert simulation.calculate("employment_income", 2026).tolist() == [9_000]
    assert simulation.calculate("employment_income_before_lsr", 2026).tolist() == [
        12_000
    ]


def test_an_entity_update_on_a_branch_keeps_the_local_base_override():
    base = "employment_income_before_lsr"
    parent = SimulationBuilder().build_from_entities(
        system, {"people": {"person": {base: {"2026": 12_000}}}}
    )
    branch = parent.get_branch("trial")
    branch.set_input(base, 2026, [8_000])

    SimulationBuilder().build_from_entities(
        system,
        {"people": {"person": {"employment_income": {"2026": 9_000}}}},
        branch,
    )

    assert branch.calculate("employment_income", 2026).tolist() == [9_000]
    assert branch.calculate(base, 2026).tolist() == [8_000]
    for name in ("employment_income", base):
        assert parent.calculate(name, 2026).tolist() == [12_000]


def test_a_reform_formula_preserves_public_overrides_in_every_year():
    class weekly_hours_worked(Variable):
        def formula_2026(person, period, parameters):
            return 5

    class fixed_hours(Reform):
        def apply(self):
            self.update_variable(weekly_hours_worked)

    reformed = fixed_hours(system)
    flat = {"weekly_hours_worked": {"2025": [15], "2026": [20]}}
    person = {"weekly_hours_worked": {"2025": 15, "2026": 20}}
    for inputs in (flat, {"people": {"parent": person}}):
        simulation = SimulationBuilder().build_from_dict(reformed, inputs)
        for year, hours in ((2025, 15), (2026, 20)):
            assert simulation.calculate("weekly_hours_worked", year).tolist() == [hours]
            assert simulation.calculate(
                "weekly_hours_worked_before_lsr", year
            ).tolist() == [0]


def test_neutralizing_one_input_still_enters_the_others():
    class no_hours(Reform):
        def apply(self):
            self.neutralize_variable("weekly_hours_worked")

    reformed = no_hours(system)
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
    person = build_entity("person", "persons", "Person", is_person=True)

    def yearly(name, **attributes):
        return type(
            name,
            (Variable,),
            {
                "value_type": float,
                "entity": person,
                "definition_period": "year",
                "label": name,
                **attributes,
            },
        )

    other = TaxBenefitSystem([person])
    other.add_variable(yearly("employment_income_before_lsr"))
    for public, base in PRE_RESPONSE_INPUTS.items():
        other.add_variable(yearly(public, adds=[base]))

    simulation = SimulationBuilder().build_from_variables(
        other, {"employment_income": {"2026": [30]}}
    )

    holder = simulation.get_holder("employment_income")
    assert [str(period) for period in holder.get_known_periods()] == ["2026"]
    assert not simulation.get_holder("employment_income_before_lsr").get_known_periods()
    assert simulation.calculate("employment_income", 2026).tolist() == [30]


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


def test_multi_person_two_year_total_preserves_other_persons_wages():
    simulation = SimulationBuilder().build_from_dict(
        system,
        {
            "people": {
                "parent": {
                    "employment_income": {"year:2026:2": 30_000, "2026": 12_000}
                },
                "partner": {"employment_income": {"2026": 9_000}},
            }
        },
    )

    assert simulation.calculate("employment_income", 2026).tolist() == [12_000, 9_000]
    assert simulation.calculate("employment_income", "year:2026:2").tolist() == [
        30_000,
        0,
    ]
    assert simulation.calculate("employment_income_before_lsr", 2026).tolist() == [0, 0]


def test_axis_with_two_year_total_stays_on_public_name():
    simulation = SimulationBuilder().build_from_dict(
        system,
        {
            "people": {
                "parent": {"employment_income": {"year:2026:2": 30_000, "2026": 12_000}}
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "period": "2026",
                        "min": 10_000,
                        "max": 20_000,
                        "count": 2,
                    }
                ]
            ],
        },
    )

    assert simulation.calculate("employment_income", 2026).tolist() == [10_000, 20_000]
    assert simulation.calculate("employment_income_before_lsr", 2026).tolist() == [0, 0]


def test_entity_build_does_not_mutate_situation_across_baseline_and_reform():
    class weekly_hours_worked(Variable):
        def formula_2026(person, period, parameters):
            return 5

    class fixed_hours(Reform):
        def apply(self):
            self.update_variable(weekly_hours_worked)

    reformed = fixed_hours(system)
    sit = {
        "people": {"parent": {"weekly_hours_worked": {"2026": 20}}},
        "axes": [
            [
                {
                    "name": "employment_income",
                    "period": "2026",
                    "min": 10_000,
                    "max": 20_000,
                    "count": 2,
                }
            ]
        ],
    }

    base_sim = SimulationBuilder().build_from_dict(system, sit)
    assert base_sim.calculate("weekly_hours_worked_before_lsr", 2026).tolist() == [
        20,
        20,
    ]
    assert "weekly_hours_worked" in sit["people"]["parent"]
    assert "weekly_hours_worked_before_lsr" not in sit["people"]["parent"]
    assert sit["axes"][0][0]["name"] == "employment_income"

    reform_sim = SimulationBuilder().build_from_dict(reformed, sit)
    assert reform_sim.calculate("weekly_hours_worked", 2026).tolist() == [20, 20]
    assert reform_sim.calculate("weekly_hours_worked_before_lsr", 2026).tolist() == [
        0,
        0,
    ]


def test_flat_monthly_and_default_period_validation():
    # Single-month flat dict moves cleanly to the pre-response variable,
    # matching entity-path behavior (year total = 1,500 -> 125/month).
    monthly_flat = SimulationBuilder().build_from_variables(
        system, {"employment_income": {"2026-01": [1_500]}}
    )
    monthly_entity = SimulationBuilder().build_from_dict(
        system, {"people": {"parent": {"employment_income": {"2026-01": 1_500}}}}
    )
    assert monthly_flat.calculate("employment_income_before_lsr", 2026).tolist() == [
        1_500
    ]
    assert (
        monthly_flat.calculate("employment_income_before_lsr", "2026-01").tolist()
        == monthly_entity.calculate("employment_income_before_lsr", "2026-01").tolist()
    )

    # Multi-year default_period stays on the public variable.
    builder = SimulationBuilder()
    builder.set_default_period("year:2026:2")
    two_year = builder.build_from_variables(system, {"employment_income": [30_000]})
    assert two_year.calculate("employment_income", "year:2026:2").tolist() == [30_000]
    assert two_year.calculate("employment_income_before_lsr", 2026).tolist() == [0]


def test_entity_multi_month_span_and_eternity_none_stay_on_public_name():
    # Multi-month spans stay on the public variable rather than migrating.
    sim_span = SimulationBuilder().build_from_dict(
        system,
        {
            "people": {
                "parent": {
                    "employment_income": {"month:2026-01:24": 24_000},
                }
            }
        },
    )
    assert not sim_span.get_holder("employment_income_before_lsr").get_known_periods()
    assert sim_span.calculate("employment_income", 2026).tolist() == [12_000]
    assert sim_span.calculate("employment_income", 2027).tolist() == [12_000]

    sim_12 = SimulationBuilder().build_from_dict(
        system,
        {
            "people": {
                "parent": {
                    "employment_income": {
                        "2026-01": 500,
                        "month:2026-01:12": 12_000,
                    }
                }
            }
        },
    )
    assert not sim_12.get_holder("employment_income_before_lsr").get_known_periods()

    # ETERNITY: None is not moved.
    sim = SimulationBuilder().build_from_dict(
        system, {"people": {"parent": {"employment_income": {"ETERNITY": None}}}}
    )
    assert not sim.get_holder("employment_income_before_lsr").get_known_periods()


def test_flat_update_length_error_uses_existing_simulation_person_count():
    sim = SimulationBuilder().build_from_variables(system, {"age": {"2026": [40, 42]}})
    # Existing simulation has 2 people; a mismatched-length flat update stays on
    # the public field name, while a matching 2-element update migrates.
    mismatched = _enter_flat_inputs_before_response(
        {"employment_income": {"2026": [12_000]}}, "2026", system, sim
    )
    assert "employment_income" in mismatched
    assert "employment_income_before_lsr" not in mismatched
    matched = _enter_flat_inputs_before_response(
        {"employment_income": {"2026": [12_000, 15_000]}}, "2026", system, sim
    )
    assert "employment_income_before_lsr" in matched
    assert "employment_income" not in matched
