"""SSI and Medicaid deeming must not repeat work for each month, caller or state.

YAML tests check values. These count calculations, so a slowdown shows without
timing anything.
"""

import ast
import cProfile
import pstats
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.periods import period
from policyengine_core.simulations import Simulation as CoreSimulation

import policyengine_us
from policyengine_us import Microsimulation, Simulation
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_child_allocation_scope import (
    ssi_parental_child_allocation_total,
)

# The Medicaid community engagement requirement applies all year in every state
# from 2028, so the state supplements calculate Medicaid in a branch.
YEAR = 2028
ROWS = [
    "co_resident_parent_1_index",
    "co_resident_parent_2_index",
    "ssi_co_resident_spouse_index",
    "is_ssi_married",
    "is_ssi_married_and_co_resident",
]
STUDENT_EARNINGS = [
    "ssi_student_earned_income",
    "ssi_ineligible_spouse_student_earned_income",
]
FACILITY = {
    "KS": ["ssi_lives_in_medical_treatment_facility"],
    "UT": ["ssi_lives_in_medical_treatment_facility"],
    "IN": ["in_resides_in_licensed_residential_facility"],
}


def family():
    """Working parents, a blind child and a working student sibling."""
    return {
        "mother": {"age": 40, "employment_income": 18_000},
        "father": {"age": 41},
        "child": {"age": 10, "is_blind": True, "parents": (1, 2)},
        "student": {
            "age": 17,
            "is_full_time_student": True,
            "employment_income": 3_000,
            "parents": (1, 2),
        },
    }


def student_couple():
    """A blind adult whose ineligible spouse is a working student."""
    return {
        "mother": {
            "age": 21,
            "is_full_time_student": True,
            "employment_income": 9_000,
        },
        "father": {"age": 25, "is_blind": True},
    }


def student_parent():
    """A blind child whose mother is a working student."""
    return {
        "mother": {
            "age": 20,
            "is_full_time_student": True,
            "employment_income": 9_000,
        },
        "father": {"age": 23, "employment_income": 6_000},
        "child": {"age": 2, "is_blind": True, "parents": (1, 2)},
    }


def situation(*households):
    """Each household is a state code and its people."""
    entities = ("tax_units", "spm_units", "families", "marital_units", "households")
    result = {"people": {}, **{entity: {} for entity in entities}}
    for number, (state, people) in enumerate(households):
        members = [f"{name}_{number}" for name in people]
        for position, (name, inputs) in enumerate(zip(members, people.values())):
            inputs = dict(inputs, person_id=10 * number + position + 1)
            for slot, parent in enumerate(inputs.pop("parents", ())):
                inputs[f"parent_{slot + 1}_id"] = 10 * number + parent
            result["people"][name] = {k: {YEAR: v} for k, v in inputs.items()}
        for entity in ("tax_units", "spm_units", "families", "households"):
            result[entity][f"unit_{number}"] = {"members": members}
        result["households"][f"unit_{number}"]["state_code"] = {YEAR: state}
        result["marital_units"][f"couple_{number}"] = {"members": members[:2]}
        for name in members[2:]:
            result["marital_units"][name] = {"members": [name]}
    return result


def count_formulas(monkeypatch, households):
    """Formula runs in calculating benefits, by (branch, variable, period)."""
    runs = Counter()
    original = CoreSimulation._run_formula

    def run_formula(simulation, variable, population, when):
        runs[id(simulation), simulation.branch_name, variable.name, str(when)] += 1
        kept.append(simulation)
        return original(simulation, variable, population, when)

    kept = []  # Keeps each branch alive, so no two share an id.
    simulation = Simulation(situation=situation(*households))
    with monkeypatch.context() as patch:
        patch.setattr(CoreSimulation, "_run_formula", run_formula)
        simulation.calculate("household_benefits", YEAR)
    return runs


def branches(runs):
    return {(key, name) for key, name, _, _ in runs}


def test_states_that_open_branches_do_not_multiply_each_others_work(monkeypatch):
    """Utah's supplement and Virginia's parental deeming each calculate Medicaid
    in a branch. Were both open, each would repeat the other's inside its own."""
    alone = [count_formulas(monkeypatch, [(state, family())]) for state in ("UT", "VA")]
    together = count_formulas(monkeypatch, [("UT", family()), ("VA", family())])
    assert len(branches(together)) <= max(len(branches(runs)) for runs in alone)
    assert sum(together.values()) < 1.2 * max(sum(runs.values()) for runs in alone)


@pytest.mark.parametrize("state", FACILITY)
def test_supplements_calculate_medicaid_only_for_a_candidate(monkeypatch, state):
    def opened(people):
        runs = count_formulas(monkeypatch, [(state, people)])
        return any(
            "ssi_state_supplement_medicaid" in name for _, name in branches(runs)
        )

    assert not opened(family())
    resident = {"age": 70, **{name: True for name in FACILITY[state]}}
    if state in ("KS", "UT"):
        resident["ssi_medicaid_pays_majority_of_care"] = True
    if state == "IN":
        # Social Security leaves no SSI payment, so Medicaid decides.
        resident["social_security_retirement"] = 14_000
    assert opened({"resident": resident})


def test_a_supplement_covers_the_people_its_formula_does():
    """Medicaid is read for the household that defined_for picks, even where the
    household's own UT input disagrees with its state code."""
    people = situation(("CA", {"resident": {"age": 70}}))
    people["households"]["unit_0"]["UT"] = {YEAR: True}
    inputs = {
        "receives_ssi": True,
        "ssi_federal_living_arrangement": "MEDICAL_TREATMENT_FACILITY",
    }
    for name, value in inputs.items():
        people["people"]["resident_0"][name] = {f"{YEAR}-01": value}
    enrolled = "medicaid_enrolled_for_ssi_state_supplement"
    for value in (True, False):
        people["people"]["resident_0"][enrolled] = {YEAR: value}
        simulation = Simulation(situation=people)
        eligible = simulation.calculate("ut_dhhs_ssp_eligible", f"{YEAR}-01")
        assert eligible.tolist() == [value]


def test_each_simulation_resolves_relationships_and_student_earnings_once(monkeypatch):
    households = [("VA", family()), ("MO", family()), ("TX", student_couple())]
    runs = count_formulas(monkeypatch, households)
    for name in ROWS + STUDENT_EARNINGS:
        counts = [n for (_, _, variable, _), n in runs.items() if variable == name]
        assert counts and max(counts) == 1, name


def count_calls(*households):
    """Function calls in calculating benefits, by function name."""
    simulation = Simulation(situation=situation(*households))
    profile = cProfile.Profile()
    profile.enable()
    simulation.calculate("household_benefits", YEAR)
    profile.disable()
    calls = Counter()
    for (_, _, name), (_, count, *_) in pstats.Stats(profile).stats.items():
        calls[name] += count
    return calls


def test_formulas_share_the_relationship_rows():
    """A formula that called these helpers itself would repeat them each month."""
    calls = count_calls(
        ("TX", family()), ("TX", student_couple()), ("TX", student_parent())
    )
    # The main simulation and the two itemization branches may each resolve
    # them once.
    assert 1 <= calls["_ssi_established_spouse_indices"] <= 3
    assert 1 <= calls["_ssi_established_marriage"] <= 6
    assert 1 <= calls["_parent_indices"] <= 12
    # Each month's student earnings, not each earlier month again.
    assert 12 <= calls["ssi_student_earnings"] <= 36
    assert 12 <= calls["ineligible_spouse_income_after_support"] <= 60


def test_only_the_shared_variables_call_the_helpers():
    """The counts above can't see a state they don't calculate. This can."""
    callers = {
        "_parent_indices": {
            "co_resident_parent_1_index.py": 1,
            "co_resident_parent_2_index.py": 1,
            # Rows in the tax unit or the marital unit, not in the household.
            "_parent_links.py": 1,
            "_spouses.py": 1,
            "_ssi_spouses.py": 1,
        },
        "_ssi_established_spouse_indices": {"ssi_co_resident_spouse_index.py": 1},
        "_ssi_established_marriage": {
            "is_ssi_married.py": 1,
            "is_ssi_married_and_co_resident.py": 1,
        },
        "ssi_student_earnings": {
            "ssi_student_earned_income.py": 1,
            # A parent's earnings under a state's own rule.
            "_ssi_parental_deemed_income.py": 1,
        },
    }
    found = {name: Counter() for name in callers}
    for path in Path(policyengine_us.__file__).parent.rglob("*.py"):
        source = "" if "tests" in path.parts else path.read_text("utf-8")
        if not any(name in source for name in callers):
            continue
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", None))
                if name in callers:
                    found[name][path.name] += 1
    assert found == callers


def test_virginia_shares_a_student_parents_earnings():
    """Virginia's Medicaid adds up a parent's student earnings in its own way."""
    calls = count_calls(("VA", student_parent()))
    assert 12 <= calls["ssi_student_earnings"] <= 36


@pytest.mark.parametrize(
    "people, name, changed",
    [
        (family(), "parent_1_id", [0, 1, 0, 1]),
        (
            {"wife": {"age": 40}, "husband": {"age": 41}},
            "is_tax_unit_dependent",
            [0, 1],
        ),
    ],
    ids=["parent", "dependent"],
)
def test_a_changed_relationship_input_is_resolved_again(people, name, changed):
    people = situation(("TX", people))
    # In one default marital unit, no one is the spouse of their own dependent.
    del people["marital_units"]
    changed = np.array(changed)

    def rows(simulation):
        return {row: np.array(simulation.calculate(row, YEAR)) for row in ROWS}

    simulation = Simulation(situation=people)
    before = rows(simulation)
    branch = simulation.get_branch("changed")
    branch.set_input(name, YEAR, changed)
    fresh = Simulation(situation=people)
    fresh.set_input(name, YEAR, changed)
    after, expected = rows(branch), rows(fresh)
    for row in ROWS:
        np.testing.assert_array_equal(after[row], expected[row], err_msg=row)
    assert any(np.any(before[row] != after[row]) for row in ROWS)
    unchanged = rows(simulation)
    for row in ROWS:
        np.testing.assert_array_equal(unchanged[row], before[row], err_msg=row)
    # Core drops what depends on a changed input only on a branch.
    simulation.set_input(name, YEAR, changed)
    after = rows(simulation)
    for row in ROWS:
        np.testing.assert_array_equal(after[row], expected[row], err_msg=row)


@pytest.mark.parametrize("on_branch", [False, True], ids=["main", "branch"])
@pytest.mark.parametrize("through", ["simulation", "holder"])
@pytest.mark.parametrize("change", ["set", "deleted"])
def test_ssi_uses_parent_ids_changed_after_a_tax_calculation(
    change, through, on_branch
):
    """Adjusted gross income stores the parents' rows, which SSI reads too."""
    people = family()
    people["mother"]["employment_income"] = 60_000
    people = situation(("TX", people))

    def child_ssi(first=None, change=None):
        simulation = Simulation(situation=people)
        if first:
            simulation.calculate(first, YEAR)
        if on_branch:
            simulation = simulation.get_branch("changed")
        for name in ("parent_1_id", "parent_2_id"):
            target, where = simulation, (name, YEAR)
            if through == "holder":
                target, where = simulation.get_holder(name), (YEAR,)
            if change == "set":
                target.set_input(*where, np.zeros(4))
            elif change == "deleted":
                target.delete_arrays(*where)
        return simulation.calculate("ssi", YEAR)[2]

    # Income is deemed to the child from the parents the ids name.
    assert 0 < child_ssi() < child_ssi(change=change)
    assert child_ssi("adjusted_gross_income", change) == child_ssi(change=change)


@pytest.mark.parametrize("name", ROWS[:3])
def test_rows_are_refused_as_inputs(name):
    people = situation(("TX", family()))
    people["people"]["child_0"][name] = {YEAR: 0}
    with pytest.raises(ValueError, match=f"{name} can't be supplied"):
        Simulation(situation=people)
    with pytest.raises(ValueError, match=f"{name} can't be supplied"):
        Microsimulation(dataset=dataset(two_households().assign(**{name: 0})))


def two_households():
    """One row per person: a couple alone, then a couple with two children."""
    unit = [1, 1, 2, 2, 2, 2]
    groups = ("tax_unit", "spm_unit", "family", "household")
    return pd.DataFrame(
        {
            "person_id": [11, 12, 21, 22, 23, 24],
            **{f"{group}_id": unit for group in groups},
            "marital_unit_id": [1, 1, 2, 2, 3, 4],
            "age": [50, 51, 40, 41, 10, 8],
            "parent_1_id": [0, 0, 0, 0, 21, 21],
            "parent_2_id": [0, 0, 0, 0, 22, 22],
        }
    )


def dataset(people):
    """A stored dataset of these people, in this order."""
    ids = [name for name in people if name.endswith("_id") and "parent" not in name]
    values = people.drop(columns=ids).assign(person_id=people.person_id)
    values["state_fips"], values["household_weight"] = 48, 1
    frame = pd.concat([people[ids], values.add_suffix(f"__{YEAR}")], axis=1)
    return Dataset.from_dataframe(frame, time_period=YEAR)


@pytest.mark.parametrize(
    "order", [[0, 1, 2, 3, 4, 5], [5, 2, 0, 4, 1, 3], [2, 3, 4, 5]]
)
def test_rows_follow_the_people_a_dataset_keeps(order):
    """Reordered or selected people name the same parents and spouses."""
    everyone = two_households()
    kept = everyone.iloc[order].reset_index(drop=True)
    simulation = Microsimulation(dataset=dataset(kept))

    def named(row):
        rows = np.asarray(simulation.calculate(row, YEAR, use_weights=False))
        ids = kept.person_id.to_numpy()
        return dict(zip(ids, np.where(rows >= 0, ids[rows], 0)))

    assert named(ROWS[0]) == dict(zip(kept.person_id, kept.parent_1_id))
    assert named(ROWS[1]) == dict(zip(kept.person_id, kept.parent_2_id))
    spouses = {11: 12, 12: 11, 21: 22, 22: 21, 23: 0, 24: 0}
    assert named(ROWS[2]) == {person: spouses[person] for person in kept.person_id}


def test_supplied_student_earnings_survive_a_later_input():
    people = situation(("TX", student_couple()))
    supplied = {f"{YEAR}-01": 123}
    people["people"]["mother_0"]["ssi_student_earned_income"] = supplied
    simulation = Simulation(situation=people)
    simulation.calculate("ssi_student_earned_income", YEAR)
    simulation.set_input("is_full_time_student", YEAR, np.zeros(2, dtype=bool))
    january, february = (
        simulation.calculate("ssi_student_earned_income", f"{YEAR}-{month}")[0]
        for month in ("01", "02")
    )
    assert (january, february) == (123, 0)


def test_allocations_are_resolved_only_for_recipients():
    simulation = Simulation(situation=situation(("TX", family())))
    person = simulation.populations["person"]
    month = period(f"{YEAR}-01")
    nobody = np.zeros(4, dtype=bool)
    np.testing.assert_array_equal(
        ssi_parental_child_allocation_total(person, month, nobody), np.zeros(4)
    )
    allocation = simulation.get_holder("ssi_ineligible_child_allocation_monthly")
    assert not allocation.get_known_periods()
    amounts = np.array([1.0, 2.0, 4.0, 8.0])
    child = np.array([False, False, True, False])
    np.testing.assert_array_equal(
        ssi_parental_child_allocation_total(person, month, child, amounts),
        [0, 0, 8, 0],
    )


def test_ohio_pays_a_candidate_without_a_medicaid_branch(monkeypatch):
    """Ohio asks for a determination under its Medicaid rules for aged, blind or
    disabled people (OAC 5160:1-5-01(C)(1)). The community engagement requirement
    doesn't apply to them, so nothing is calculated again in a branch."""
    resident = {"resident": {"age": 70, "oh_rss_certified": True}}
    runs = count_formulas(monkeypatch, [("OH", family()), ("OH", resident)])
    assert any(name == "oh_rss_medicaid_eligible" for _, _, name, _ in runs)
    assert not any(
        "ssi_state_supplement_medicaid" in name for _, name in branches(runs)
    )
    simulation = Simulation(situation=situation(("OH", resident)))
    assert simulation.calculate("oh_rss", YEAR)[0] > 0
