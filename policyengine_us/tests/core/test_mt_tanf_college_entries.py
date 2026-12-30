"""A college entry that a program writes after the household's own counts.

The students enter false for K-12 school, so full-time study that isn't college
is training: 12 x $575 = $6,900 for a parent and a student in 2026.
"""

import numpy as np
import pytest

from policyengine_us import Simulation


def simulation(college, k12=False, other=None):
    """A parent and a student, and a second home first or last with college in 2026."""
    people = {
        "parent": {"person_id": 1, "age": 41},
        "student": {
            "person_id": 2,
            "parent_1_id": 1,
            "age": 18,
            "is_related_to_head_or_spouse": True,
            "is_tax_unit_dependent": True,
            "is_in_secondary_school": True,
            "is_full_time_student": True,
            "mt_tanf_school_attendance": "ATTENDING",
        },
        "other": {"person_id": 3, "age": 30, "is_full_time_college_student": True},
    }
    if k12 is not None:
        people["student"]["is_in_k12_school"] = k12
    people = {
        name: {variable: {2026: value} for variable, value in entries.items()}
        for name, entries in people.items()
    }
    if college:
        people["student"]["is_full_time_college_student"] = college
    homes = {"home": ["parent", "student"], "second": ["other"]}
    order = {None: ["home"], "first": ["second", "home"], "last": ["home", "second"]}
    order = order[other]
    situation = {"people": {name: people[name] for h in order for name in homes[h]}}
    for group in ("families", "spm_units", "tax_units", "households"):
        situation[group] = {home: {"members": [*homes[home]]} for home in order}
    for home in order:
        situation["households"][home]["state_code"] = {2026: "MT"}
    return Simulation(situation=situation)


@pytest.mark.parametrize(
    "college_in_2025, grant",
    [
        # College from 2025 on isn't training equivalent to high school.
        (True, 0),
        # Out of college, the full-time study is training: 12 x $575 = $6,900.
        (False, 6_900),
    ],
)
def test_the_household_entry_holds_without_a_later_one(college_in_2025, grant):
    result = simulation({2025: college_in_2025}).calculate("mt_tanf", 2026)
    np.testing.assert_allclose(result, [grant])


@pytest.mark.parametrize("college_in_2025", [True, False])
def test_college_that_a_program_enters_later_is_not_training(college_in_2025):
    later = simulation({2025: college_in_2025})
    later.set_input("is_full_time_college_student", 2026, np.array([False, True]))
    # Part-time high school and full-time college at 18: $0 of 12 x $575.
    np.testing.assert_allclose(later.calculate("mt_tanf", 2026), [0])


@pytest.mark.parametrize("other", [None, "first", "last"])
@pytest.mark.parametrize(
    "k12, college, grant",
    [
        # College from 2025 on, as the program entered it: $0 of 12 x $575.
        (False, {}, 0),
        # With K-12 blank, part-time high school alone shows no training: $0.
        (None, {}, 0),
        # The student's own false for 2026 ends college: 12 x $575 = $6,900.
        (False, {2026: False}, 6_900),
    ],
)
def test_a_program_entry_for_2025_beside_another_family(k12, college, grant, other):
    earlier = simulation(college, k12, other)
    homes = {None: [True], "first": [False, True], "last": [True, False]}[other]
    people = [[False, True] if student else [False] for student in homes]
    earlier.set_input("is_full_time_college_student", 2025, np.concatenate(people))
    # The second home has an adult and no child: $0.
    expected = [grant if student else 0 for student in homes]
    np.testing.assert_allclose(earlier.calculate("mt_tanf", 2026), expected)
