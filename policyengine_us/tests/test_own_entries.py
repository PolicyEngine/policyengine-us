from types import SimpleNamespace

import numpy as np
import pytest
from policyengine_core.periods import period
from policyengine_core.simulations.simulation_builder import SimulationBuilder

from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)

YEAR = period(2026)
MONTH = period("2026-03")

# Entity, variable, period, explicit zero/false/default choice, other answer.
INPUTS = [
    ("person", "railroad_benefits", YEAR, 0, 1200),
    ("person", "ssi", MONTH, 0, 100),
    ("person", "is_military", YEAR, False, True),
    ("person", "takes_up_ssi_if_eligible", YEAR, False, True),
    ("person", "american_opportunity_credit_claimed_prior_years", YEAR, 0, 2),
    ("person", "ssi_category", YEAR, "NONE", "AGED"),
    ("tax_unit", "recapture_of_investment_credit", YEAR, 0, 1200),
    ("tax_unit", "slcsp", MONTH, 0, 100),
    ("tax_unit", "tax_unit_files_schedule_f", YEAR, False, True),
    ("tax_unit", "takes_up_eitc", YEAR, False, True),
    ("tax_unit", "eitc_child_count", YEAR, 0, 2),
    (
        "tax_unit",
        "clean_vehicle_credit_prior_year_filing_status",
        YEAR,
        "SINGLE",
        "JOINT",
    ),
    ("spm_unit", "spm_unit_pre_subsidy_childcare_expenses", YEAR, 0, 1200),
    ("spm_unit", "ebb_monthly", MONTH, 0, 100),
    ("spm_unit", "enrolled_in_ebb", YEAR, False, True),
    ("spm_unit", "takes_up_snap_if_eligible", YEAR, False, True),
    ("spm_unit", "ri_liheap_household_size", YEAR, 0, 2),
    ("spm_unit", "school_meal_tier", YEAR, "PAID", "FREE"),
    ("household", "local_sales_tax_rate", YEAR, 0, 0.02),
    ("household", "slcsp_age_0", MONTH, 0, 100),
    ("household", "in_wilmington", YEAR, False, True),
    ("household", "tenant_pays_utilities", YEAR, False, True),
    ("household", "household_vehicles_owned", YEAR, 0, 2),
    ("household", "local_sales_tax_table", YEAR, "A", "B"),
]


@pytest.mark.parametrize("answer", ["blank", "zero", "value"])
@pytest.mark.parametrize("neighbor", ["alone", "first", "last"])
def test_own_entries(answer, neighbor):
    # Exercise all 24 inputs together, with one fresh population per layout.
    homes = {"target": answer}
    if neighbor == "first":
        homes = {"other": "value", **homes}
    elif neighbor == "last":
        homes["other"] = "value"
    situation = {"people": {home: {} for home in homes}}
    for group in ("tax_units", "spm_units", "households"):
        situation[group] = {home: {"members": [home]} for home in homes}
    expected = []
    for entity, name, when, zero, value in INPUTS:
        rows = situation["people" if entity == "person" else entity + "s"]
        values = []
        for home, kind in homes.items():
            item = {"blank": None, "zero": zero, "value": value}[kind]
            values.append(item)
            if item is not None:
                rows[home][name] = {str(when): item}
        expected.append(values)

    sim = SimulationBuilder().build_from_entities(system, situation)
    for (entity, name, when, _, _), values in zip(INPUTS, expected):
        population = sim.populations[entity]
        assert entered_values(population, name, when) == values, name
        assert reported(population, name, when).tolist() == [
            kind != "blank" for kind in homes.values()
        ], name


def test_builder_default_period_and_yearly_input_for_month():
    builder = SimulationBuilder()
    builder.set_default_period("2026")
    sim = builder.build_from_entities(
        system,
        {
            "people": {
                "a": {"is_military": False, "ssi": {2026: 0}},
                "b": {"is_military": {"2025": True}, "ssi": {"2026": 1200}},
                "c": {},
            },
        },
    )
    people = sim.populations["person"]
    assert reported(people, "is_military", YEAR).tolist() == [True, False, False]
    assert reported(people, "is_military", period(2025)).tolist() == [
        False,
        True,
        False,
    ]
    assert reported(people, "ssi", MONTH).tolist() == [True, True, False]
    assert entered_values(people, "ssi", MONTH) == [0, 1200, None]


def test_branch_inherits_pre_response_wages_but_parent_misses_branch_inputs():
    sim = Simulation(
        situation={
            "people": {"a": {}, "b": {"employment_income_before_lsr": {2026: 0}}}
        }
    )
    branch = sim.get_branch("copy", clone_system=False)
    people = branch.populations["person"]
    assert reported(people, "employment_income", YEAR).tolist() == [False, True]
    branch.set_input("is_military", 2026, np.array([True, False]))
    assert not reported(sim.populations["person"], "is_military", YEAR).any()


def test_direct_array_without_individual_records():
    sim = Simulation(situation={"age": [16, 17]})
    sim.set_input("is_military", 2026, np.array([False, True]))
    people = sim.populations["person"]
    assert entered_values(people, "is_military", YEAR) is None
    assert reported(people, "is_military", YEAR).tolist() == [True, True]


def test_chart_repeats_original_rows():
    sim = Simulation(
        situation={
            "people": {"a": {}, "b": {"is_military": {2026: False}}},
            "axes": [
                [{"name": "age", "period": "2026", "min": 20, "max": 40, "count": 3}]
            ],
        }
    )
    people = sim.populations["person"]
    assert reported(people, "is_military", YEAR).tolist() == [False, True] * 3


def test_other_family_reporting_no_school_does_not_override_pupil_assumption():
    situation = {"people": {}}
    for group in ("tax_units", "spm_units", "households"):
        situation[group] = {}
    for home in ("a", "b"):
        parent, pupil = home + "_parent", home + "_pupil"
        situation["people"][parent] = {"age": {2026: 35}}
        situation["people"][pupil] = {
            "age": {2026: 17},
            "employment_income": {2026: 6000},
            "is_full_time_student": {2026: False},
        }
        for group in ("tax_units", "spm_units", "households"):
            situation[group][home] = {"members": [parent, pupil]}
        situation["households"][home]["state_code"] = {2026: "DE"}
    situation["people"]["b_pupil"]["is_in_k12_school"] = {2026: False}
    sim = Simulation(situation=situation)
    # DSSM 11003.9.1(6)(E) excludes minor pupils' wages. The second
    # teenager is not in school, so the family counts 6,000 / 12.
    np.testing.assert_array_equal(
        sim.calculate("de_poc_countable_income", MONTH), [0.0000, 500.0000]
    )


def test_null_record_is_blank():
    population = SimpleNamespace(
        count=2,
        entity=SimpleNamespace(plural="people"),
        simulation=SimpleNamespace(
            situation_input={"people": {"a": None, "b": {"is_military": {2026: False}}}}
        ),
    )
    assert entered_values(population, "is_military", YEAR) == [None, False]


def test_delaware_reexports_shared_helpers():
    from policyengine_us.tools import own_entries

    assert reported is own_entries.reported
    assert entered_values is own_entries.entered_values
