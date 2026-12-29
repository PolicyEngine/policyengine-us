"""Exercise raw situation entries that the YAML runner normalizes."""

import pytest

from policyengine_us import Simulation


def grants(*homes):
    situation = {"people": {}}
    for index, home in enumerate(homes):
        members = []
        for position, person in enumerate(home):
            name = f"person_{index}_{position}"
            situation["people"][name] = person
            members.append(name)
        for group in ("families", "spm_units", "tax_units", "households"):
            unit = {"members": members}
            if group == "households":
                unit["state_code"] = "HI"
            situation.setdefault(group, {})[f"home_{index}"] = unit
    return Simulation(situation=situation).calculate("hi_tanf", 2026).tolist()


@pytest.mark.parametrize("year", [None, "2026", 2026])
@pytest.mark.parametrize(
    "name, value, expected",
    [
        # Monthly standard $627, less $617 unearned or
        # ($1,500 - $300 - $200) x 45% = $450 earned.
        ("is_parent", True, 7_524),
        ("tanf_gross_unearned_income", 7_404, 120),
        ("tanf_gross_earned_income", 18_000, 2_124),
    ],
)
def test_parent_entries(year, name, value, expected):
    entry = value if year is None else {year: value}
    assert grants([{"age": 40, name: entry}, {"age": 8}]) == [expected]


@pytest.mark.parametrize("entry", [None, {"2026": None}])
def test_missing_parent_entry(entry):
    assert grants([{"age": 40, "is_parent": entry}, {"age": 8}]) == [7_524]


def test_siblings_without_parent():
    assert grants([{"age": age, "is_parent": False} for age in (17, 4)]) == [0]


@pytest.mark.parametrize("reverse", [False, True])
def test_income_total_only_overrides_own_sources(reverse):
    # Separate sources round down to $617 and $0 per month.
    homes = [
        [{"age": 40, "tanf_gross_unearned_income": 7_404}, {"age": 8}],
        [{"age": 32, "pension_income": 7_413, "interest_income": 3}, {"age": 5}],
    ]
    if reverse:
        homes.reverse()
    assert grants(*homes) == [120, 120]


def test_parent_answer_only_applies_to_own_home():
    siblings = [{"age": age, "is_parent": {2026: False}} for age in (17, 4)]
    unspecified = [{"age": 17}, {"age": 4}]
    assert grants(siblings) == [0]
    assert grants(unspecified) == [9_408]
    assert grants(siblings, unspecified) == [0, 9_408]
