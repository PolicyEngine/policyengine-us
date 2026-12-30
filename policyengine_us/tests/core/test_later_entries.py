"""An amount that a script sets after the build counts as entered.

``reported`` and ``entered_values`` tell an entry from a blank by the household
records, which don't learn of an array that a script sets later with
``simulation.set_input``. The rules that ask them must pay the same for the same
amounts, whether the records hold them or a script sets them afterwards. The
inputs that the model sets for itself, while it builds a simulation or on a
branch inside a formula, leave a blank blank.
"""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.periods import period as to_period
from policyengine_core.reforms import Reform
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.variables import Variable

from policyengine_us import Microsimulation, Simulation
from policyengine_us.entities import Person
from policyengine_us.system import system
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_income import (
    yearly_amount,
)
from policyengine_us.variables.gov.states.il.hfs._yearly_countable_income import (
    hbwd_input_cents,
)
from policyengine_us.variables.gov.states.il.isbe.eligibility.il_isbe_was_teen_parent_at_first_birth import (
    isbe_parent,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_support_ties_known import (
    reported_nonparent,
)

YEAR = 2026
MONTHS = [f"{YEAR}-{month:02}" for month in range(1, 13)]
SCHOOL = "is_in_k12_school"
STUDENT = "is_full_time_student"
EARNED = "tanf_gross_earned_income"
WAGES = "employment_income"


def families(state, *homes):
    """The records of one household for each dictionary of people."""
    people, groups = {}, {}
    for number, home in enumerate(homes):
        members = {f"{name}_{number}": entries for name, entries in home.items()}
        people |= members
        groups[f"home_{number}"] = list(members)
    return {
        "people": people,
        "spm_units": {name: {"members": group} for name, group in groups.items()},
        "households": {
            name: {"members": group, "state_code": {YEAR: state}}
            for name, group in groups.items()
        },
    }


def parent_and_child(state, name=None, values=(), period=YEAR):
    """A parent and a child of 4 in full-time care, and an entry for each.

    ``None`` leaves that person's entry blank.
    """
    parent = {"age": {YEAR: 35}}
    child = {
        "age": {YEAR: 4},
        "childcare_hours_per_day": {YEAR: 8},
        "childcare_days_per_week": {YEAR: 5},
    }
    for person, value in zip((parent, child), values):
        if value is not None:
            person[name] = {period: value}
    return Simulation(situation=families(state, {"parent": parent, "child": child}))


def who_entered(simulation, name, period=YEAR):
    population = simulation.populations[
        simulation.tax_benefit_system.variables[name].entity.key
    ]
    return reported(population, name, to_period(period)).tolist()


# --- The same amounts pay the same, in the records or afterwards ----------------


def test_a_yearly_answer_in_delaware():
    def simulation(answers=None):
        parent = {"age": {YEAR: 35}}
        child = {"age": {YEAR: 15}, WAGES: {YEAR: 12_000}}
        if answers:
            parent[SCHOOL], child[SCHOOL] = ({YEAR: answer} for answer in answers)
        return Simulation(situation=families("DE", {"parent": parent, "child": child}))

    def income(simulation):
        return simulation.calculate("de_poc_countable_income", MONTHS[0])

    later = simulation()
    later.set_input(SCHOOL, YEAR, np.array([False, False]))
    # A pupil's pay doesn't count, and without an answer a child of 15 is a pupil.
    np.testing.assert_allclose(income(simulation()), [0])
    # $12,000 / 12 = $1,000. False is also the default, and still an answer.
    np.testing.assert_allclose(income(simulation([False, False])), [1_000])
    np.testing.assert_allclose(income(later), [1_000])


def test_a_monthly_amount_in_kentucky():
    def simulation(amounts=None):
        parent = {"age": {YEAR: 35}, WAGES: {YEAR: 12_000}}
        child = {"age": {YEAR: 5}}
        if amounts:
            parent[EARNED], child[EARNED] = ({MONTHS[0]: value} for value in amounts)
        return Simulation(situation=families("KY", {"parent": parent, "child": child}))

    def earnings(simulation):
        months = MONTHS[:2]
        name = "ky_ktap_gross_earned_income"
        return [simulation.calculate(name, month).tolist() for month in months]

    later = simulation()
    later.set_input(EARNED, MONTHS[0], np.array([0.0, 0.0]))
    # The entry of $0 replaces January's $12,000 / 12 and leaves February's.
    assert earnings(simulation()) == [[1_000, 0], [1_000, 0]]
    assert earnings(simulation([0, 0])) == [[0, 0], [1_000, 0]]
    assert earnings(later) == [[0, 0], [1_000, 0]]


def _authorized_hours(simulation):
    name = "ne_child_care_subsidy_authorized_weekly_hours"
    return simulation.calculate(name, MONTHS[0])


def _hbwd_cents(simulation):
    person = simulation.person
    name = "il_hbwd_countable_earned_income"
    return hbwd_input_cents(person, name, to_period(MONTHS[0]), np.zeros(person.count))


@pytest.mark.parametrize(
    "state, name, values, ask, blank, entered",
    [
        # 8 hours on 5 days without an entry, and 20 with one.
        (
            "NE",
            "childcare_hours_per_week",
            [0, 20],
            _authorized_hours,
            [0, 40],
            [0, 20],
        ),
        (
            "IL",
            "is_parent",
            [True, False],
            lambda simulation: isbe_parent(simulation.person, to_period(YEAR)),
            [False, False],
            [True, False],
        ),
        (
            "ME",
            "is_parent",
            [False, False],
            lambda simulation: reported_nonparent(simulation.person, to_period(YEAR)),
            [False, False],
            [True, True],
        ),
        # A twelfth of $10,000 isn't a whole cent, and the year is $10,000 still.
        (
            "IL",
            "il_hbwd_countable_earned_income",
            [10_000, 0],
            _hbwd_cents,
            [0, 0],
            [1_000_000, 0],
        ),
    ],
    ids=["ne-hours", "il-parent", "me-parent", "il-yearly-earnings"],
)
def test_rules_that_read_the_entered_values(state, name, values, ask, blank, entered):
    later = parent_and_child(state)
    later.set_input(name, YEAR, np.array(values))
    np.testing.assert_allclose(ask(parent_and_child(state)), blank)
    np.testing.assert_allclose(ask(parent_and_child(state, name, values)), entered)
    np.testing.assert_allclose(ask(later), entered)


def test_a_yearly_amount_of_a_monthly_family_total_in_illinois():
    later = parent_and_child("IL")
    later.set_input("il_ccap_countable_income", YEAR, np.array([12_000.0]))
    annual = yearly_amount(
        later.spm_unit,
        to_period(MONTHS[0]),
        None,
        "il_ccap_countable_income",
        lambda spm_unit, period, parameters: np.zeros(spm_unit.count),
    )
    np.testing.assert_allclose(annual, [12_000])


def test_a_later_answer_replaces_the_one_in_the_records():
    def simulation(receives_snap):
        records = families("TX", {"adult": {"age": {YEAR: 40}, WAGES: {YEAR: 200_000}}})
        records["spm_units"]["home_0"]["receives_snap"] = dict.fromkeys(
            MONTHS, receives_snap
        )
        return Simulation(situation=records)

    later = simulation(True)
    for month in MONTHS:
        later.set_input("receives_snap", month, np.array([False]))
    # Only SNAP qualifies a household with this income.
    eligible = [
        case.calculate("tx_ceap_eligible", YEAR).tolist()
        for case in (simulation(True), simulation(False), later)
    ]
    assert eligible == [[True], [False], [False]]


# --- What an array set later covers ---------------------------------------------


def test_a_full_array_covers_both_families():
    records = families(
        "KY",
        {"parent": {"age": {YEAR: 35}, EARNED: {MONTHS[0]: 500}}},
        {"parent": {"age": {YEAR: 35}, WAGES: {YEAR: 12_000}}},
    )
    simulation = Simulation(situation=records)
    month = to_period(MONTHS[0])
    assert who_entered(simulation, EARNED, month) == [True, False]
    assert entered_values(simulation.person, EARNED, month) == [500, None]

    simulation.set_input(EARNED, month, np.array([300.0, 0.0]))
    assert who_entered(simulation, EARNED, month) == [True, True]
    assert entered_values(simulation.person, EARNED, month) == [300, 0]


def test_one_variable_marks_no_other():
    simulation = parent_and_child("DE", STUDENT, [None, True])
    simulation.set_input(SCHOOL, YEAR, np.array([False, False]))
    assert who_entered(simulation, SCHOOL) == [True, True]
    # The records still decide about the other one.
    assert who_entered(simulation, STUDENT) == [False, True]
    assert who_entered(simulation, EARNED, MONTHS[0]) == [False, False]


def test_an_amount_covers_the_months_it_fills():
    simulation = parent_and_child("KY")
    simulation.set_input(EARNED, MONTHS[2], np.array([300.0, 0.0]))
    entered = [who_entered(simulation, EARNED, month)[1] for month in MONTHS]
    assert entered == [month == MONTHS[2] for month in MONTHS]

    simulation = parent_and_child("KY")
    simulation.set_input(EARNED, YEAR, np.array([1_200.0, 0.0]))
    assert all(who_entered(simulation, EARNED, month)[1] for month in MONTHS)
    assert who_entered(simulation, EARNED, f"{YEAR + 1}-01") == [False, False]


def test_a_year_leaves_a_month_in_the_records_alone():
    simulation = parent_and_child("KY", EARNED, [300, None], period=MONTHS[2])
    simulation.set_input(EARNED, YEAR, np.array([1_400.0, 2_200.0]))
    march, april = map(to_period, MONTHS[2:4])
    # Core keeps March and divides the other $1,100 and $2,200 over 11 months.
    assert entered_values(simulation.person, EARNED, march) == [300, None]
    assert entered_values(simulation.person, EARNED, april) == [100, 200]
    assert who_entered(simulation, EARNED, march) == [True, False]
    assert who_entered(simulation, EARNED, april) == [True, True]


@pytest.mark.parametrize("name", [WAGES, f"{WAGES}_before_lsr"])
def test_wages_count_under_either_name(name):
    simulation = parent_and_child("DE", WAGES, [9_000, None])
    assert who_entered(simulation, WAGES) == [True, False]
    simulation.set_input(name, YEAR, np.array([500.0, 0.0]))
    assert who_entered(simulation, WAGES) == [True, True]
    assert entered_values(simulation.person, WAGES, to_period(YEAR)) == [500, 0]


@pytest.mark.parametrize(
    "state, name, period, value",
    [
        # Nobody was in care in December. That is the default, and an answer.
        ("KY", "ky_ssp_category", f"{YEAR - 1}-12", "NONE"),
        ("PR", "actc_earned_income", YEAR, 12_000.0),
    ],
)
def test_choices_and_tax_unit_amounts_count_too(state, name, period, value):
    records = families(state, {"adult": {"age": {YEAR: 70}}})
    records["tax_units"] = {"return": {"members": ["adult_0"]}}
    simulation = Simulation(situation=records)
    assert who_entered(simulation, name, period) == [False]
    simulation.set_input(name, period, np.array([value]))
    assert who_entered(simulation, name, period) == [True]


def test_core_simulations_and_holders_count_too():
    records = families("DE", {"parent": {"age": {YEAR: 35}}})
    built_by_core = SimulationBuilder().build_from_dict(system, records)
    through_holder = Simulation(situation=records)
    assert who_entered(built_by_core, SCHOOL) == [False]
    built_by_core.set_input(SCHOOL, YEAR, np.array([False]))
    through_holder.get_holder(SCHOOL).set_input(to_period(YEAR), np.array([False]))
    assert who_entered(built_by_core, SCHOOL) == [True]
    assert who_entered(through_holder, SCHOOL) == [True]


# --- Branches and deletions ------------------------------------------------------


def test_a_branch_starts_with_the_entries_and_keeps_its_own():
    simulation = parent_and_child("DE")
    simulation.set_input(SCHOOL, YEAR, np.array([False, False]))
    branch = simulation.get_branch("later")
    branch.set_input(STUDENT, YEAR, np.array([False, False]))
    assert who_entered(branch, SCHOOL) == who_entered(branch, STUDENT) == [True, True]
    assert who_entered(simulation, STUDENT) == [False, False]

    branch.delete_arrays(SCHOOL)
    assert who_entered(branch, SCHOOL) == [False, False]
    assert who_entered(simulation, SCHOOL) == [True, True]


class asks_on_a_branch(Variable):
    value_type = bool
    entity = Person
    definition_period = "year"
    label = "Whether a school answer that a formula sets on a branch counts as entered"

    def formula(person, period, parameters):
        with person.simulation.temporary_branch("asks") as branch:
            branch.set_input(SCHOOL, period, np.ones(person.count, dtype=bool))
            return reported(branch.person, SCHOOL, period)


class AsksOnABranch(Reform):
    def apply(self):
        self.update_variable(asks_on_a_branch)


def test_a_formula_enters_nothing():
    in_records, set_later, deleted, blank = (YEAR + number for number in range(4))
    records = families("DE", {"one": {"age": {YEAR: 35}}, "two": {"age": {YEAR: 35}}})
    records["people"]["one_0"][SCHOOL] = {in_records: False}
    simulation = Simulation(situation=records, reform=AsksOnABranch)
    for year in (set_later, deleted):
        simulation.set_input(SCHOOL, year, np.array([False, False]))
    simulation.delete_arrays(SCHOOL, to_period(deleted))
    answers = {
        year: simulation.calculate("asks_on_a_branch", year).tolist()
        for year in (in_records, set_later, deleted, blank)
    }
    assert answers == {
        in_records: [True, False],
        set_later: [True, True],
        deleted: [False, False],
        blank: [False, False],
    }


# --- The model's own steps while it builds a simulation --------------------------


def noted(simulation):
    """The inputs that would count as set by a script."""
    return [
        name
        for name in simulation.input_variables
        if getattr(simulation.get_holder(name), "_later_entries", None)
    ]


class NoChange(Reform):
    def apply(self):
        pass


def test_building_enters_nothing():
    records = families(
        "DE",
        {
            "one": {
                "age": {YEAR: 70},
                WAGES: {YEAR: 12_000},
                "social_security_retirement": {YEAR: 1_200},
            },
            "two": {"age": {YEAR: 35}},
        },
    )
    home = records["households"]["home_0"]
    home["state_code_str"] = home.pop("state_code")
    simulation = Simulation(situation=records, reform=NoChange)
    # The baseline branches off before the simulation is finished.
    for arm in (simulation, simulation.baseline):
        # The model has moved the state and the wages to these names.
        assert {"state_code", f"{WAGES}_before_lsr"} <= set(arm.input_variables)
        assert noted(arm) == []
        assert who_entered(arm, WAGES) == [True, False]
    for arm in (simulation, simulation.baseline):
        arm.set_input(WAGES, YEAR, np.array([12_000.0, 0.0]))
        assert who_entered(arm, WAGES) == [True, True]


def test_loading_a_dataset_enters_nothing():
    columns = {
        f"{entity}_id": [0, 1]
        for entity in (
            *("person", "household", "tax_unit"),
            *("spm_unit", "family", "marital_unit"),
        )
    }
    columns |= {
        f"age__{YEAR}": [35, 40],
        f"{WAGES}__{YEAR}": [12_000, 0],
        f"state_fips__{YEAR}": [10, 10],
        f"household_weight__{YEAR}": [1, 1],
    }
    dataset = Dataset.from_dataframe(pd.DataFrame(columns), time_period=YEAR)
    simulation = Microsimulation(dataset=dataset)
    assert f"{WAGES}_before_lsr" in simulation.input_variables
    assert noted(simulation) == []
    simulation.set_input(SCHOOL, YEAR, np.array([False, False]))
    assert noted(simulation) == [SCHOOL]
    assert who_entered(simulation, SCHOOL) == [True, True]
