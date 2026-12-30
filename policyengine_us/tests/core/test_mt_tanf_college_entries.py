"""A college entry that a program writes after the household's own counts."""

import numpy as np
import pytest

from policyengine_us import Simulation


def simulation(college_in_2025):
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
    }
    people = {
        name: {variable: {2026: value} for variable, value in entries.items()}
        for name, entries in people.items()
    }
    people["student"]["is_full_time_college_student"] = {2025: college_in_2025}
    situation = {"people": people}
    for group in ("families", "spm_units", "tax_units", "households"):
        situation[group] = {"home": {"members": list(people)}}
    situation["households"]["home"]["state_code"] = {2026: "MT"}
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
    result = simulation(college_in_2025).calculate("mt_tanf", 2026)
    np.testing.assert_allclose(result, [grant])


@pytest.mark.parametrize("college_in_2025", [True, False])
def test_college_that_a_program_enters_later_is_not_training(college_in_2025):
    later = simulation(college_in_2025)
    later.set_input("is_full_time_college_student", 2026, np.array([False, True]))
    # Part-time high school and full-time college at 18: $0 of 12 x $575.
    np.testing.assert_allclose(later.calculate("mt_tanf", 2026), [0])
