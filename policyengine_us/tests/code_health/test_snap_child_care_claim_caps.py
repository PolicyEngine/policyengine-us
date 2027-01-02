"""No state limits the SNAP student child care claim in two ways at once.

`per_household.yaml` lists the states that allow one claim per household, and
`per_child.yaml` those that allow one claim per child under six.
`meets_snap_parent_exception` reads both. If a state were true in both on the
same date, the household limit would win and the child limit would do nothing.

Checked: on every date in either file, no state is true in both. Both files
must also list the same states, so a missing state cannot hide from the check.

The check reads the parameter files without importing the model.
"""

from pathlib import Path

import yaml

CAPS = (
    Path(__file__).resolve().parents[2]
    / "parameters/gov/usda/snap/student/child_care_claim_cap"
)


def state_values(path: Path) -> dict:
    """Each state's dated values, as {state: {ISO date: bool}}."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {
        state: {str(date): value for date, value in values.items()}
        for state, values in data.items()
        if state not in ("description", "metadata")
    }


def value_on(values: dict, date: str) -> bool:
    """The latest value that started on or before the date, else False."""
    started = [start for start in values if start <= date]
    return values[max(started)] if started else False


def overlaps(first: dict, second: dict) -> list:
    """(state, date) pairs where both files are true."""
    return [
        (state, date)
        for state in sorted(set(first) & set(second))
        for date in sorted(set(first[state]) | set(second[state]))
        if value_on(first[state], date) and value_on(second[state], date)
    ]


def test_overlaps_are_found():
    household = {
        "AA": {"2005-01-01": False, "2020-01-01": True},
        "BB": {"2005-01-01": True, "2020-01-01": False},
        "CC": {"2005-01-01": True},
    }
    child = {
        # Starts while the household limit is on.
        "AA": {"2005-01-01": False, "2022-01-01": True},
        # Starts on the day the household limit ends.
        "BB": {"2005-01-01": False, "2020-01-01": True},
        "CC": {"2005-01-01": False},
    }
    assert overlaps(household, child) == [("AA", "2022-01-01")]
    assert overlaps(child, household) == [("AA", "2022-01-01")]


def test_no_state_has_both_limits():
    household = state_values(CAPS / "per_household.yaml")
    child = state_values(CAPS / "per_child.yaml")
    assert set(household) == set(child)
    assert any(True in values.values() for values in household.values())
    assert any(True in values.values() for values in child.values())
    assert overlaps(household, child) == []


def test_main_caregiver_follows_state_limit():
    household = state_values(CAPS / "per_household.yaml")
    child = state_values(CAPS / "per_child.yaml")
    caregiver = state_values(CAPS / "main_caregiver.yaml")
    assert set(caregiver) == set(child) == set(household)
    for state, values in caregiver.items():
        for date in set(values) | set(household[state]) | set(child[state]):
            limited = value_on(household[state], date) or value_on(child[state], date)
            assert value_on(values, date) == (
                state in {"AR", "CA", "IL", "KS", "WA"} and limited
            ), (state, date)
