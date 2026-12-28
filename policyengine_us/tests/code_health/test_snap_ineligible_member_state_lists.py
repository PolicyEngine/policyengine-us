"""Check the state lists for SNAP income of ineligible noncitizens together.

A state counts all of the income under both tests, counts all of it under the
gross income test only, or prorates it (7 CFR 273.11(c)(3)(i)). So a state is on
at most one of the lists that cover the same immigration statuses. Each dated
block replaces the one before it, so a state left out of a later block silently
goes back to prorating. Every departure is listed here with its reason.

The check reads the parameter files without importing the model.
"""

import datetime
from pathlib import Path

import yaml


FOLDER = (
    Path(__file__).resolve().parents[2]
    / "parameters/gov/usda/snap/income/ineligible_members"
)
# Lists for the statuses in pre_prwora_statuses.yaml. A state is on at most one.
# The undocumented-only lists cover one of those statuses, UNDOCUMENTED.
EXCLUSIVE_LISTS = (
    "count_all_income_states",
    "gross_test_full_count_states",
    "count_all_undocumented_only_income_states",
    "gross_test_full_count_undocumented_only_states",
)
ALL_LISTS = (
    *EXCLUSIVE_LISTS,
    "count_all_battered_and_trafficking_income_states",
    # This list says who pays the bills. A state on it can be on another list.
    "sole_income_member_pays_states",
    # These lists are about bills beside TANF that the model calculates. A state on
    # one of them can be on another list.
    "calculated_tanf_bills_by_payer_states",
    "calculated_tanf_full_bills_states",
)
# (list, state, date of the first block without the state)
KNOWN_DEPARTURES = {
    # Maine prorates from April 5, 2026: 10-144 CMR ch. 301, Sec. 444-4(2)(B).
    ("count_all_income_states", "ME", "2026-04-05"),
    # Indiana counts all of this income under both tests from April 2026, so it
    # moves to count_all_income_states: manual 3445.50.00.
    ("gross_test_full_count_states", "IN", "2026-04-01"),
}


def load(name):
    """The list's blocks as {ISO date: states}, in date order."""
    values = yaml.safe_load((FOLDER / f"{name}.yaml").read_text())["values"]
    return {
        (date.isoformat() if isinstance(date, datetime.date) else date): states
        for date, states in sorted(values.items(), key=lambda item: str(item[0]))
    }


def states_on(blocks, date):
    """The states in the latest block that starts on or before ``date``."""
    starts = [start for start in blocks if start <= date]
    return set(blocks[max(starts)]) if starts else set()


def overlaps(lists):
    """(date, state) pairs where a state is on more than one list."""
    dates = sorted({date for blocks in lists for date in blocks})
    found = set()
    for date in dates:
        seen = set()
        for blocks in lists:
            states = states_on(blocks, date)
            found |= {(date, state) for state in seen & states}
            seen |= states
    return found


def departures(name, blocks):
    """(list, state, date) for every state missing from the next block."""
    dates = list(blocks)
    return {
        (name, state, later)
        for earlier, later in zip(dates, dates[1:])
        for state in set(blocks[earlier]) - set(blocks[later])
    }


def test_every_state_list_in_the_folder_is_checked():
    assert {path.stem for path in FOLDER.glob("*_states.yaml")} == set(ALL_LISTS)


def test_no_state_is_on_two_lists_for_the_same_statuses():
    assert overlaps([load(name) for name in EXCLUSIVE_LISTS]) == set()


def test_every_state_that_leaves_a_list_is_explained():
    found = set().union(*(departures(name, load(name)) for name in ALL_LISTS))
    assert found == KNOWN_DEPARTURES


def test_no_block_repeats_a_state():
    for name in ALL_LISTS:
        for date, states in load(name).items():
            assert len(states) == len(set(states)), f"{name}, {date}"


def test_the_checks_find_an_overlap_and_a_departure():
    first = {"2018-01-01": ["AA", "BB"], "2026-04-01": ["AA"]}
    second = {"2018-01-01": ["CC"], "2026-03-01": ["BB", "CC"]}
    assert overlaps([first, second]) == {("2026-03-01", "BB")}
    assert departures("first", first) == {("first", "BB", "2026-04-01")}
    assert departures("second", second) == set()
