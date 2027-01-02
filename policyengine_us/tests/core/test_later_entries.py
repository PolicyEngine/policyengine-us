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
from policyengine_us.tools.social_security_inputs import (
    export_source_inputs,
    reload_source_inputs,
)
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
HBWD_EARNINGS = "il_hbwd_countable_earned_income"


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


def working_teen(*answers):
    """A parent and a child of 15 who earns $12,000, and whether each is in school.

    ``None``, or no answer at all, leaves that person's entry blank.
    """
    parent = {"age": {YEAR: 35}}
    child = {"age": {YEAR: 15}, WAGES: {YEAR: 12_000}}
    for person, answer in zip((parent, child), answers):
        if answer is not None:
            person[SCHOOL] = {YEAR: answer}
    return Simulation(situation=families("DE", {"parent": parent, "child": child}))


def countable_income(simulation):
    return simulation.calculate("de_poc_countable_income", MONTHS[0])


def who_entered(simulation, name, period=YEAR):
    population = simulation.populations[
        simulation.tax_benefit_system.variables[name].entity.key
    ]
    return reported(population, name, to_period(period)).tolist()


# --- The same amounts pay the same, in the records or afterwards ----------------


def test_a_yearly_answer_in_delaware():
    later = working_teen()
    later.set_input(SCHOOL, YEAR, np.array([False, False]))
    # A pupil's pay doesn't count, and without an answer a child of 15 is a pupil.
    np.testing.assert_allclose(countable_income(working_teen()), [0])
    # $12,000 / 12 = $1,000. False is also the default, and still an answer.
    np.testing.assert_allclose(countable_income(working_teen(False, False)), [1_000])
    np.testing.assert_allclose(countable_income(later), [1_000])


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


def _hbwd_cents(simulation, month=MONTHS[0]):
    person, blank = simulation.person, np.zeros(simulation.person.count)
    return hbwd_input_cents(person, HBWD_EARNINGS, to_period(month), blank)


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
            HBWD_EARNINGS,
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


def test_a_blank_charge_that_is_read_and_set_again_stays_blank():
    charge = "pre_subsidy_childcare_expenses"
    adult = {"age": {YEAR: 35}}
    child = {
        "age": {YEAR: 4},
        "is_tax_unit_dependent": {YEAR: True},
        "is_in_foster_care": {MONTHS[0]: True},
        "childcare_hours_per_day": {YEAR: 8},
        "childcare_days_per_week": {YEAR: 5},
    }
    itemized = child | {charge: {YEAR: 15_000}}
    records = families(
        "ME", {"adult": adult, "child": itemized}, {"adult": adult, "child": child}
    )
    units = records["spm_units"]
    records["tax_units"] = {name: dict(unit) for name, unit in units.items()}
    for name, bill in (("home_0", 15_000), ("home_1", 12_000)):
        units[name][f"spm_unit_{charge}"] = {YEAR: bill}

    def ward_charges(simulation):
        return simulation.calculate("me_ccap_ward_charge", MONTHS[0])

    # The first child's own charge is $15,000 / 12 a month. The second one, the only
    # child in care there, takes the family's bill of $12,000 / 12.
    np.testing.assert_allclose(
        ward_charges(Simulation(situation=records)), [0, 1_250, 0, 1_000]
    )
    # Beside an entered charge, the model stores -0.0 for each blank.
    again = Simulation(situation=records)
    again.set_input(charge, YEAR, again.calculate(charge, YEAR))
    assert who_entered(again, charge) == [False, True, False, False]
    np.testing.assert_allclose(ward_charges(again), [0, 1_250, 0, 1_000])
    # A script's own zero is an entry of free care, so the bill has no child.
    free = Simulation(situation=records)
    free.set_input(charge, YEAR, np.array([0.0, 15_000.0, 0.0, 0.0]))
    assert who_entered(free, charge) == [True] * 4
    np.testing.assert_allclose(ward_charges(free), [0, 1_250, 0, 0])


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

    branch.set_input(SCHOOL, YEAR, np.array([True, False]))
    year = to_period(YEAR)
    assert entered_values(branch.person, SCHOOL, year) == [True, False]
    assert entered_values(simulation.person, SCHOOL, year) == [False, False]

    branch.delete_arrays(SCHOOL)
    assert who_entered(branch, SCHOOL) == [False, False]
    assert who_entered(simulation, SCHOOL) == [True, True]


class asks_on_a_branch(Variable):
    value_type = bool
    entity = Person
    definition_period = "year"
    label = "Whether an entered false survives a true that a formula sets on a branch"

    def formula(person, period, parameters):
        with person.simulation.temporary_branch("asks") as branch:
            branch.set_input(SCHOOL, period, np.ones(person.count, dtype=bool))
            values = entered_values(branch.person, SCHOOL, period)
            entered_false = np.array([value is False for value in values])
            return reported(branch.person, SCHOOL, period) & entered_false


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
    # A dataset has no household records, so its array counts for everybody.
    assert who_entered(simulation, WAGES) == [True, True]
    assert entered_values(simulation.person, WAGES, to_period(YEAR)) is None
    simulation.set_input(SCHOOL, YEAR, np.array([False, False]))
    assert noted(simulation) == [SCHOOL]
    assert who_entered(simulation, SCHOOL) == [True, True]


def test_a_reloaded_snapshot_enters_nothing():
    def reloaded():
        return reload_source_inputs(export_source_inputs(working_teen(False)))

    simulation = reloaded()
    assert noted(simulation) == []
    # The child still has no answer, so the model takes a child of 15 for a pupil.
    np.testing.assert_allclose(countable_income(simulation), [0])
    # What a script sets after the reload is an entry: $12,000 / 12 = $1,000.
    simulation = reloaded()
    simulation.set_input(SCHOOL, YEAR, [False, False])
    np.testing.assert_allclose(countable_income(simulation), [1_000])


def test_an_array_on_another_branch_is_no_entry_here():
    simulation = working_teen(False)
    answers = np.array([False, False])
    holder = simulation.get_holder(SCHOOL)
    holder.set_input(to_period(YEAR), answers, branch_name="other")
    assert who_entered(simulation, SCHOOL) == [True, False]
    np.testing.assert_allclose(countable_income(simulation), [0])


# --- The script's own numbers ----------------------------------------------------


@pytest.mark.parametrize(
    "wages, eligible",
    [
        (148_514.03, True),
        (148_514.04, True),
        (np.float32(148_514.04), True),
        (148_514.05, False),
    ],
)
def test_later_wages_keep_their_cents_in_delaware(wages, eligible):
    october = MONTHS[9]
    records = families("DE", {"one": {"age": {YEAR: 40}, WAGES: {YEAR: 148_514.04}}})
    records["spm_units"]["home_0"] |= {
        "spm_unit_size": {YEAR: 7},
        "de_poc_enrolled": {october: True},
        "de_poc_at_redetermination": {october: True},
    }
    simulation = Simulation(situation=records)
    simulation.set_input(WAGES, YEAR, np.array([wages]))
    # The limit for seven people is $129,424 x 1.35 x 0.85 = $148,514.04 a year.
    # In 32 bits, $148,514.04 and $148,514.05 are both 148,514.046875, which is
    # what a script gets if it reads the wages before it sets them again.
    result = simulation.calculate("de_poc_income_eligible", october)
    assert result.tolist() == [eligible]


@pytest.mark.parametrize(
    "hours, eligible",
    [(18.372093, False), (np.float32(18.372093), False), (18.372094, True)],
)
def test_later_hours_keep_their_decimals_in_south_dakota(hours, eligible):
    worker = {
        "age": {YEAR: 30},
        "weekly_hours_worked": {YEAR: 18.372093},
        WAGES: {YEAR: 12_000},
    }
    simulation = Simulation(situation=families("SD", {"worker": worker}))
    simulation.set_input("weekly_hours_worked", YEAR, np.array([hours]))
    # 79 hours a month are 79 / 4.3 = 18.37209302 a week. Any more is rounded up
    # to 80, the minimum. In 32 bits, all of these are 18.37209320, and a number that
    # a script has read back is still the entered 18.372093. The pay of
    # $12,000 / 12 = $1,000 is above 80 x $7.25 = $580.
    result = simulation.calculate("sd_cca_parent_in_eligible_activity", "2026-08")
    assert result.tolist() == [eligible]


@pytest.mark.parametrize("earnings, premium", [(250.99, 0), (250.999, 6), (251.0, 6)])
def test_a_later_month_is_rounded_as_a_month_in_illinois(earnings, premium):
    january = MONTHS[0]
    worker = {
        "age": {YEAR: 40},
        "il_hbwd_eligible": {january: True},
        HBWD_EARNINGS: {january: 250.999},
        "il_hbwd_countable_unearned_income": {january: 0},
    }
    simulation = Simulation(situation=families("IL", {"worker": worker}))
    simulation.set_input(HBWD_EARNINGS, january, np.array([earnings]))
    # $250.999 is $251.00 to the cent, and the premium of $6 starts at $251.
    result = simulation.calculate("il_hbwd_premium", january)
    np.testing.assert_allclose(result, [premium])


@pytest.mark.parametrize("set_again", [False, True])
def test_a_later_year_leaves_a_month_as_it_was_in_illinois(set_again):
    january, february = MONTHS[:2]
    simulation = parent_and_child("IL", HBWD_EARNINGS, [250.999, None], january)
    if set_again:
        simulation.set_input(HBWD_EARNINGS, january, np.array([250.999, 0.0]))
    simulation.set_input(HBWD_EARNINGS, YEAR, np.array([10_250.999, 0.0]))
    # January stays a month: $251.00 x 12 = $3,012. The other $10,000 are divided
    # over 11 months, and $909.0909 x 12 = $10,909.09, not $909.09 x 12.
    np.testing.assert_allclose(_hbwd_cents(simulation), [301_200, 0])
    np.testing.assert_allclose(_hbwd_cents(simulation, february), [1_090_909, 0])


# --- What the model can read, and what says nothing new --------------------------


@pytest.mark.parametrize("yes", [" true ", b"True", True])
def test_a_yes_written_as_text_keeps_the_energy_payment_in_texas(yes):
    def simulation(entries):
        retiree = {"age": {YEAR: 70}, "social_security_retirement": {YEAR: 30_000}}
        records = families("TX", {"retiree": retiree})
        records["spm_units"]["home_0"] |= {"electricity_expense": {YEAR: 960}} | entries
        return Simulation(situation=records)

    receives_snap = {"receives_snap": dict.fromkeys(MONTHS, True)}
    later = simulation(receives_snap)
    for month in MONTHS:
        later.set_input("receives_snap", month, np.array([yes]))
    january = to_period(MONTHS[0])
    assert entered_values(later.spm_unit, "receives_snap", january) == [True]
    # $30,000 is over 150% of the poverty line for one person, so the household
    # qualifies through SNAP only. Its bill of $960 is under the largest payment.
    payments = [
        case.calculate("tx_ceap", YEAR).tolist()
        for case in (simulation({}), simulation(receives_snap), later)
    ]
    assert payments == [[0], [960], [960]]


@pytest.mark.parametrize(
    "charges",
    [
        [0, 25_000],
        np.array([0, 25_000], dtype=object),
        np.array(["0", "25000"]),
        np.array([0.0, 25_000.0]),
    ],
    ids=["list", "objects", "text", "numbers"],
)
def test_a_charge_is_read_from_any_array_in_delaware(charges):
    parent = {"age": {YEAR: 30}, WAGES: {YEAR: 20_000}}
    infant = {
        "age": {YEAR: 0},
        "is_tax_unit_dependent": {YEAR: True},
        "childcare_hours_per_day": {YEAR: 8},
    }
    records = families("DE", {"parent": parent, "infant": infant})
    records["tax_units"] = {"return": {"members": list(records["people"])}}
    simulation = Simulation(situation=records)
    simulation.set_input("pre_subsidy_childcare_expenses", YEAR, charges)
    # The center rate for an infant is $325 a week, x 52 / 12 = $1,408.33. Below
    # 150% of the poverty line the family pays no fee.
    result = simulation.calculate("de_poc", MONTHS[0])
    np.testing.assert_allclose(result, [1_408.33], atol=0.01)


def test_an_amount_written_as_a_sum_in_delaware():
    records = families("DE", {"parent": {"age": {YEAR: 35}}})
    simulation = Simulation(situation=records)
    simulation.set_input(WAGES, YEAR, "10_000 + 2_000")
    assert entered_values(simulation.person, WAGES, to_period(YEAR)) == [12_000]
    np.testing.assert_allclose(countable_income(simulation), [1_000])


def two_families_with_a_working_teenager():
    """Main's own case in de_poc.yaml. Only the second teenager has answers."""
    parent = {
        "age": {YEAR: 35},
        WAGES: {YEAR: 36_000},
        "is_tax_unit_dependent": {YEAR: False},
    }
    child = {
        "age": {YEAR: 4},
        "is_tax_unit_dependent": {YEAR: True},
        "childcare_hours_per_day": {YEAR: 8},
    }
    teen = {
        "age": {YEAR: 17},
        "is_tax_unit_dependent": {YEAR: True},
        WAGES: {YEAR: 20_000},
    }
    worker = teen | {SCHOOL: {YEAR: False}, STUDENT: {YEAR: False}}
    records = families(
        "DE",
        {"parent": parent, "child": child, "teen": teen},
        {"parent": parent, "child": child, "teen": worker},
    )
    units = records["spm_units"]
    records["tax_units"] = {name: dict(unit) for name, unit in units.items()}
    for unit in units.values():
        unit["spm_unit_pre_subsidy_childcare_expenses"] = {YEAR: 12_000}
    return Simulation(situation=records)


def test_answers_read_and_set_again_unchanged_in_delaware():
    simulation = two_families_with_a_working_teenager()
    answers = simulation.calculate(SCHOOL, YEAR)
    simulation.set_input(SCHOOL, YEAR, answers)
    # Nobody has answered for the first teenager, who is still taken for a pupil.
    # The center rate of $255 x 52 / 12 = $1,105 pays for the child of 4. The second
    # teenager's pay counts, and the family is over the limit.
    assert who_entered(simulation, SCHOOL) == [False] * 5 + [True]
    np.testing.assert_allclose(simulation.calculate("de_poc", MONTHS[0]), [1_105, 0])


@pytest.mark.parametrize("answers", [[False] * 6, np.zeros(6)])
def test_a_scripts_own_answers_count_if_the_simulation_holds_the_same(answers):
    simulation = two_families_with_a_working_teenager()
    assert simulation.calculate(SCHOOL, YEAR).tolist() == [False] * 6
    simulation.set_input(SCHOOL, YEAR, answers)
    # Both teenagers are out of school, and $20,000 of pay puts both families over
    # the limit.
    assert who_entered(simulation, SCHOOL) == [True] * 6
    np.testing.assert_allclose(simulation.calculate("de_poc", MONTHS[0]), [0, 0])


# --- A copy of an array that the script read --------------------------------------


@pytest.mark.parametrize("copied", [True, False])
def test_a_copy_set_again_unchanged_in_delaware(copied):
    simulation = two_families_with_a_working_teenager()
    answers = simulation.calculate(SCHOOL, YEAR)
    # A new array with the same numbers in the same format can't be told from a copy.
    answers = answers.copy() if copied else np.zeros(6, dtype=bool)
    simulation.set_input(SCHOOL, YEAR, answers)
    assert who_entered(simulation, SCHOOL) == [False] * 5 + [True]
    np.testing.assert_allclose(simulation.calculate("de_poc", MONTHS[0]), [1_105, 0])


@pytest.mark.parametrize("person", [5, 2])
def test_a_copy_enters_a_value_only_where_it_changes_one_in_delaware(person):
    simulation = two_families_with_a_working_teenager()
    answers = simulation.calculate(SCHOOL, YEAR).copy()
    answers[person] = True
    simulation.set_input(SCHOOL, YEAR, answers)
    # One teenager is in school now. The first one is taken for a pupil with and
    # without an answer, and the second one was entered as out of school.
    assert who_entered(simulation, SCHOOL) == [False] * 2 + [
        person == 2,
        False,
        False,
        True,
    ]
    second = 1_105 if person == 5 else 0
    payments = simulation.calculate("de_poc", MONTHS[0])
    np.testing.assert_allclose(payments, [1_105, second])


@pytest.mark.parametrize("parent_answer", [None, False])
@pytest.mark.parametrize("changed", [None, 0, 1])
def test_a_copy_in_one_family_in_delaware(parent_answer, changed):
    simulation = working_teen(parent_answer)
    answers = simulation.calculate(SCHOOL, YEAR).copy()
    if changed == 1 and parent_answer is None:
        # With both answers blank, age 15 already implies K-12 attendance.
        # A full-time student outside K-12 still qualifies under DSSM 11003.9.1(6)(E).
        assert answers.tolist() == [False, True]
        simulation.set_input(STUDENT, YEAR, [False, True])
        answers[1] = False
    elif changed is not None:
        answers[changed] = True
    simulation.set_input(SCHOOL, YEAR, answers)
    # The child of 15 has no answer of its own, or is in school.
    assert who_entered(simulation, SCHOOL) == [
        parent_answer is False or changed == 0,
        changed == 1,
    ]
    np.testing.assert_allclose(countable_income(simulation), [0])


def test_a_copy_after_the_scripts_own_answers_in_delaware():
    simulation = working_teen()
    simulation.set_input(SCHOOL, YEAR, [False, False])
    answers = simulation.calculate(SCHOOL, YEAR).copy()
    answers[0] = True
    simulation.set_input(SCHOOL, YEAR, answers)
    # The script has said that the child isn't in school: $12,000 / 12 = $1,000.
    assert who_entered(simulation, SCHOOL) == [True, True]
    np.testing.assert_allclose(countable_income(simulation), [1_000])


@pytest.mark.parametrize("order", [1, -1])
@pytest.mark.parametrize("read", [MONTHS[0], YEAR])
def test_a_copy_of_monthly_pay_in_kentucky(order, read):
    homes = [
        {"parent": {"age": {YEAR: 35}}, "child": {"age": {YEAR: 5}}},
        {
            "parent": {"age": {YEAR: 35}, WAGES: {YEAR: 12_000}},
            "child": {"age": {YEAR: 5}},
        },
    ][::order]
    simulation = Simulation(situation=families("KY", *homes))
    pay = simulation.calculate(EARNED, read).copy()
    first, second = (0, 2) if order == 1 else (2, 0)
    pay[first] = 300 if read != YEAR else 3_600
    simulation.set_input(EARNED, read, pay)
    january = to_period(MONTHS[0])
    # The second parent has no entry, so the $12,000 / 12 of wages count.
    assert who_entered(simulation, EARNED, january) == [n == first for n in range(4)]
    result = simulation.calculate("ky_ktap_gross_earned_income", january)
    expected = [0] * 4
    expected[first], expected[second] = 300, 1_000
    np.testing.assert_allclose(result, expected)


def test_a_copy_leaves_a_year_in_the_records_a_year_in_illinois():
    january = MONTHS[0]
    worker = {
        "age": {YEAR: 40},
        "il_hbwd_eligible": {january: True},
        "il_hbwd_countable_unearned_income": {january: 0},
    }
    yearly = worker | {HBWD_EARNINGS: {YEAR: 3_011.99}}
    simulation = Simulation(situation=families("IL", {"one": yearly}, {"two": worker}))
    pay = simulation.calculate(HBWD_EARNINGS, january).copy()
    pay[1] = 400
    simulation.set_input(HBWD_EARNINGS, january, pay)
    # $3,011.99 a year is under $251 x 12 = $3,012, where the premium of $6 starts.
    np.testing.assert_allclose(_hbwd_cents(simulation), [301_199, 480_000])
    np.testing.assert_allclose(simulation.calculate("il_hbwd_premium", january), [0, 6])


def test_an_array_that_a_script_changes_and_sets_again_holds_its_new_numbers():
    simulation = parent_and_child("DE")
    hours = np.array([10, 0], dtype=np.float32)
    simulation.set_input("weekly_hours_worked", YEAR, hours)
    hours[0] = 30
    simulation.set_input("weekly_hours_worked", YEAR, hours)
    year = to_period(YEAR)
    entered = entered_values(simulation.person, "weekly_hours_worked", year)
    assert entered == [30, 0]


def test_an_enrollment_month_before_the_first_modeled_year_in_delaware():
    october = MONTHS[9]
    parent = {"age": {YEAR: 30}, WAGES: {YEAR: 36_000}}
    records = families("DE", {"parent": parent, "child": {"age": {YEAR: 4}}})
    records["spm_units"]["home_0"]["de_poc_enrolled"] = {october: True}
    simulation = Simulation(situation=records)
    simulation.set_input("de_poc_enrolled", "2014-12", np.array([False]))
    # No fee is known for 2014, so none caps October's: 7% of $36,000 / 12.
    result = simulation.calculate("de_poc_copay", october)
    np.testing.assert_allclose(result, [210], atol=0.01)


# --- Where a later array meets a chart, or a date ---------------------------------


def test_a_later_array_stands_before_a_chart_in_kentucky():
    records = families(
        "KY", {"parent": {"age": {YEAR: 35}}, "child": {"age": {YEAR: 5}}}
    )
    axis = {"name": EARNED, "period": str(YEAR), "min": 0, "max": 24_000, "count": 2}
    simulation = Simulation(situation=records | {"axes": [[axis]]})
    january, february = map(to_period, MONTHS[:2])

    def entered(month):
        return entered_values(simulation.person, EARNED, month)

    # The chart gives the parent $0 and $24,000 / 12. The child has no entry.
    assert entered(january) == [0, None, 2_000, None]
    # Read and set again unchanged, it is still the chart's.
    simulation.set_input(EARNED, january, simulation.calculate(EARNED, january))
    assert entered(january) == [0, None, 2_000, None]
    # The script's own array has an amount for each person at each point.
    simulation.set_input(EARNED, january, np.array([300.0, 0.0, 500.0, 0.0]))
    assert entered(january) == [300, 0, 500, 0]
    assert who_entered(simulation, EARNED, january) == [True] * 4
    # It fills January only, so the chart stands in February.
    assert entered(february) == [0, None, 2_000, None]
    name = "ky_ktap_gross_earned_income"
    assert simulation.calculate(name, january).tolist() == [300, 0, 500, 0]
    assert simulation.calculate(name, february).tolist() == [0, 0, 2_000, 0]


@pytest.mark.parametrize(
    "written",
    [
        f"{YEAR}-01",
        f"{YEAR}-1",
        f"month:{YEAR}-01",
        f"{YEAR}-01-01",
        f"day:{YEAR}-01-01",
    ],
)
def test_a_later_month_counts_however_it_is_written_in_illinois(written):
    january, february = MONTHS[:2]
    worker = {
        "age": {YEAR: 40},
        "il_hbwd_eligible": {january: True},
        "il_hbwd_countable_unearned_income": {january: 0},
    }
    simulation = Simulation(situation=families("IL", {"worker": worker}))
    simulation.set_input(HBWD_EARNINGS, written, np.array([250.999]))
    person = simulation.person
    assert entered_values(person, HBWD_EARNINGS, to_period(january)) == [250.999]
    assert who_entered(simulation, HBWD_EARNINGS, february) == [False]
    # A month's $250.999 is $251.00 to the cent, where the premium of $6 starts.
    np.testing.assert_allclose(simulation.calculate("il_hbwd_premium", january), [6])


def test_an_array_read_and_set_again_with_a_date_stays_blank_in_delaware():
    first_day = f"{YEAR}-01-01"
    simulation = working_teen()
    simulation.set_input(SCHOOL, first_day, simulation.calculate(SCHOOL, YEAR))
    assert who_entered(simulation, SCHOOL) == [False, False]
    np.testing.assert_allclose(countable_income(simulation), [0])
    # The script's own answers for the year count: $12,000 / 12 = $1,000.
    simulation = working_teen()
    simulation.set_input(SCHOOL, first_day, np.array([False, False]))
    assert who_entered(simulation, SCHOOL) == [True, True]
    np.testing.assert_allclose(countable_income(simulation), [1_000])


def hbwd_workers(count, recorded=None):
    worker = {
        "age": {YEAR: 47},
        "is_disabled": {YEAR: True},
        "il_hbwd_eligible": {YEAR: True},
        "il_aabd_expense_exemption_person": {YEAR: 200 * 12},
        "il_hbwd_countable_unearned_income": {YEAR: 0},
    }
    if recorded is not None:
        worker[HBWD_EARNINGS] = {YEAR: recorded}
    return Simulation(
        situation=families("IL", *({"worker": worker} for _ in range(count)))
    )


def copy_hbwd_months(simulation, changed=None):
    for month in MONTHS:
        pay = simulation.calculate(HBWD_EARNINGS, month).copy()
        if changed is not None:
            pay[changed] = 500.999
        simulation.set_input(HBWD_EARNINGS, month, pay)


def test_hbwd_copied_months_keep_annual_cents():
    # 89 Ill. Adm. Code 120.510(n)(3), zero unearned income. At $251,
    # $501, $751 and $1,001 times 12, the higher monthly premium starts.
    earnings = [
        3_011.95,
        3_011.99,
        3_012,
        3_012.01,
        6_011.98,
        6_011.99,
        6_012,
        6_012.01,
        9_011.98,
        9_011.99,
        9_012,
        9_012.01,
        12_011.98,
        12_011.99,
        12_012,
        12_012.01,
    ]
    monthly = [0, 0, 6, 6, 6, 6, 13, 13, 13, 13, 19, 19, 19, 19, 25, 25]
    for copy in (False, True):
        simulation = hbwd_workers(len(earnings))
        simulation.set_input(HBWD_EARNINGS, YEAR, earnings)
        if copy:
            copy_hbwd_months(simulation)
        np.testing.assert_array_equal(
            simulation.calculate("il_hbwd_premium", YEAR), np.array(monthly) * 12
        )


@pytest.mark.parametrize("changed", [0, 1])
def test_hbwd_copied_months_change_only_one_family(changed):
    simulation = hbwd_workers(2)
    simulation.set_input(HBWD_EARNINGS, YEAR, [6_011.98, 6_011.98])
    copy_hbwd_months(simulation, changed)
    # $500.999 rounds to $501 as a monthly entry. The unchanged worker
    # keeps $6,011.98 a year, below $501 x 12.
    monthly = [6, 6]
    monthly[changed] = 13
    np.testing.assert_array_equal(
        simulation.calculate("il_hbwd_premium", YEAR), np.array(monthly) * 12
    )


def test_hbwd_copied_months_leave_recorded_year_unchanged():
    for copy in (False, True):
        simulation = hbwd_workers(1, recorded=6_011.98)
        if copy:
            copy_hbwd_months(simulation)
        assert simulation.calculate("il_hbwd_premium", YEAR).tolist() == [6 * 12]


def test_hbwd_copied_months_after_monthly_entries():
    simulation = hbwd_workers(1)
    for month in MONTHS:
        simulation.set_input(HBWD_EARNINGS, month, [501.00])
    copy_hbwd_months(simulation)
    assert simulation.calculate("il_hbwd_premium", YEAR).tolist() == [13 * 12]


def test_hbwd_copied_months_after_a_year_fills_remaining_months():
    simulation = hbwd_workers(1)
    for month in MONTHS[:2]:
        simulation.set_input(HBWD_EARNINGS, month, [501.00])
    simulation.set_input(HBWD_EARNINGS, YEAR, [6_011.98])
    copy_hbwd_months(simulation)
    # The first two months keep $501. The other ten get $5,009.98 / 10,
    # less than $501 even though each share rounds to $501.00.
    assert simulation.calculate("il_hbwd_premium", YEAR).tolist() == [2 * 13 + 10 * 6]


@pytest.mark.parametrize("charge, payment", [(-0.0, 2_210.0000), (0.0, 1_105.0000)])
def test_delaware_list_charge(charge, payment):
    def child(age):
        return {
            "age": {YEAR: age},
            "is_tax_unit_dependent": {YEAR: True},
            "childcare_hours_per_day": {YEAR: 8},
        }

    parent = {"age": {YEAR: 35}, WAGES: {YEAR: 24_000}}
    records = families("DE", {"parent": parent, "younger": child(3), "older": child(4)})
    unit = records["spm_units"]["home_0"]
    records["tax_units"] = {"home_0": dict(unit)}
    unit["spm_unit_pre_subsidy_childcare_expenses"] = {YEAR: 12_000}
    simulation = Simulation(situation=records)
    simulation.set_input("pre_subsidy_childcare_expenses", YEAR, [0.0, 5_000.0, charge])
    # No copay at $24,000. Each billed preschooler gets $255 x 52 / 12 = $1,105.
    # -0.0 leaves the second bill unknown ($2,210 total), +0.0 means free care.
    assert simulation.calculate("de_poc", MONTHS[0]).tolist() == [payment]


def delaware_fee_home():
    return {
        "parent": {"age": {YEAR: 46}, WAGES: {YEAR: 36_000}},
        "child": {
            "age": {YEAR: 12},
            "is_tax_unit_dependent": {YEAR: True},
            "childcare_hours_per_day": {YEAR: 3},
        },
    }


@pytest.mark.parametrize("fees", [(210, None), (None, 210), (210,), (None,), (0, None)])
def test_delaware_starting_fees(fees):
    records = families("DE", *(delaware_fee_home() for _ in fees))
    for unit, fee in zip(records["spm_units"].values(), fees):
        unit["de_poc_enrolled"] = {"2026-10": True}
        if fee is not None:
            unit["de_poc_copay"] = {"2026-09": fee}
    simulation = Simulation(situation=records)
    simulation.set_input("de_poc_enrolled", "2026-09", [False] * len(fees))
    # Above 150% of poverty, 7% x $36,000 / 12 = $210. Only an entered
    # lower starting fee caps that family's payment under DSSM 11004.11(4).
    expected = [0.0000 if fee == 0 else 210.0000 for fee in fees]
    assert simulation.calculate("de_poc_copay", "2026-10").tolist() == expected


@pytest.mark.parametrize(
    "start, renewal, annual",
    [
        ("2014-12", None, 1_890.0000),
        ("2014-12", 0, 1_890.0000),
        ("2014-12", 210, 2_520.0000),
        ("2015-01", None, 1_890.0000),
        ("2015-02", None, 1_890.0000),
        ("2016-01", None, 1_890.0000),
    ],
)
def test_delaware_early_fee(start, renewal, annual):
    records = families("DE", delaware_fee_home())
    unit = records["spm_units"]["home_0"]
    unit["de_poc_enrolled"] = {start: False, **dict.fromkeys(MONTHS, True)}
    unit["de_poc_copay"] = {start: 0}
    if renewal is not None:
        # Otherwise Core carries October's renewal into November and December.
        unit["de_poc_at_redetermination"] = {
            "2026-10": True,
            "2026-11": False,
            "2026-12": False,
        }
        unit["de_poc_copay"]["2026-10"] = renewal
    simulation = Simulation(situation=records)
    # DSSM 11004.9.5 and 11004.11(2),(4): a renewal resets the cap.
    # Without its entry two families fit. At 7% x $36,000 / 12 = $210,
    # a $0 renewal gives 9 x $210 = $1,890, a $210 renewal 12 x $210 = $2,520.
    assert simulation.calculate("de_poc_copay", YEAR).tolist() == [annual]


@pytest.mark.parametrize("change_neighbor", [False, True])
def test_delaware_copied_cents(change_neighbor):
    wages = [148_514.03, 148_514.04, 148_514.05, 36_000.00]
    records = families("DE", *({"adult": {"age": {YEAR: 40}}} for _ in wages))
    for unit in records["spm_units"].values():
        unit["spm_unit_size"] = {YEAR: 7}
        unit["de_poc_enrolled"] = {"2026-10": True}
        unit["de_poc_at_redetermination"] = {"2026-10": True}
    simulation = Simulation(situation=records)
    simulation.set_input(WAGES, YEAR, wages)
    copied = simulation.calculate(WAGES, YEAR).copy()
    if change_neighbor:
        copied[-1] = 150_000
    simulation.set_input(WAGES, YEAR, copied)
    # Seven people's renewal limit is $129,424 x 1.35 x 85% = $148,514.04.
    # A copy stores both the limit and one cent above as $148,514.046875.
    eligible = simulation.calculate("de_poc_income_eligible", "2026-10")
    assert eligible.tolist() == [True, True, False, not change_neighbor]
