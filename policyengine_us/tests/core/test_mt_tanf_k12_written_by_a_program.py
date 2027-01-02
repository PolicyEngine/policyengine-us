"""A K-12 entry that a program writes after the households were built.

A later array answers for every person, even when a household originally
entered is_in_k12_school. A parent and a student get $575 a month in 2026.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

JULY = {f"2026-{m:02}": 17 if m < 7 else 18 for m in range(1, 13)}
# Full-time high school until August, then none.
LEAVES = {
    f"2026-{m:02}": "FULL_TIME_HIGH_SCHOOL" if m < 9 else "NONE" for m in range(1, 13)
}
STUDENTS = {
    "pupil": {"age": 10, "is_in_k12_school": True},
    # Annual age alone would put both leavers outside the K-12 default.
    "January leaver": {
        "age": 18,
        "monthly_age": {**dict.fromkeys(JULY, 18), "2026-01": 17},
        "mt_tanf_school_attendance": {
            **dict.fromkeys(JULY, "NONE"),
            "2026-01": "FULL_TIME_HIGH_SCHOOL",
        },
    },
    "August leaver": {
        "age": 18,
        "monthly_age": JULY,
        "mt_tanf_school_attendance": LEAVES,
    },
    # Already 18, in full-time high school until August.
    "leaver of 18": {"age": 18, "mt_tanf_school_attendance": LEAVES},
    # 18 in July, equivalent training from September.
    "trainee from September": {
        "age": 17,
        "monthly_age": JULY,
        "mt_tanf_school_attendance": LEAVES,
    },
}


def grants(students, written):
    people, members = {}, {}
    for n, name in enumerate(students):
        members[f"home{n}"] = [f"parent{n}", f"student{n}"]
        people[f"parent{n}"] = {"person_id": 2 * n + 1, "age": 41}
        people[f"student{n}"] = {
            "person_id": 2 * n + 2,
            "parent_1_id": 2 * n + 1,
            "is_related_to_head_or_spouse": True,
            "is_tax_unit_dependent": True,
            "is_in_secondary_school": True,
            "is_full_time_student": True,
            **STUDENTS[name],
        }
    situation = {
        "people": {
            name: {k: v if isinstance(v, dict) else {2026: v} for k, v in row.items()}
            for name, row in people.items()
        }
    }
    for group in ("families", "spm_units", "tax_units", "households"):
        situation[group] = {name: {"members": [*who]} for name, who in members.items()}
    for household in situation["households"].values():
        household["state_code"] = {2026: "MT"}
    simulation = Simulation(situation=situation)
    if written is not None:
        array = [value for in_k12 in written for value in (False, in_k12)]
        simulation.set_input("is_in_k12_school", 2026, np.array(array))
    return simulation.calculate("mt_tanf", 2026)


@pytest.mark.parametrize(
    "student, written, grant",
    [
        # In K-12, so the months after August aren't training: 8 x $575.
        ("leaver of 18", True, 4_600),
        # Not in K-12, so the full-time study from September is training.
        ("leaver of 18", False, 6_900),
        ("trainee from September", False, 6_900),
        # In K-12 or nothing written: six months under 18, July and August.
        # Without an entry the training isn't known, so this is the amount for a
        # student who left school. Entering the training months gives 12 x $575.
        ("trainee from September", True, 4_600),
        ("trainee from September", None, 4_600),
    ],
)
def test_a_written_array_counts_as_an_entry(student, written, grant):
    written = None if written is None else [written]
    np.testing.assert_allclose(grants([student], written), [grant])


@pytest.mark.parametrize("order", [1, -1])
def test_a_written_array_holds_for_each_home(order):
    homes = [("leaver of 18", True, 4_600), ("trainee from September", False, 6_900)]
    names, written, expected = zip(*homes[::order])
    np.testing.assert_allclose(grants(names, written), expected)


@pytest.mark.parametrize("order", [1, -1])
def test_later_array_beside_an_original_school_entry(order):
    # ARM 37.78.103(35) and TANF 001, two people without income.
    homes = [
        # Under 18 through January only, then out of school: 1 x $575.
        ("January leaver", True, 575.0000),
        # Under 18 through June, still in school July and August: 8 x $575.
        ("August leaver", True, 4_600.0000),
        # Full-time equivalent training after August: 12 x $575.
        ("trainee from September", False, 6_900.0000),
        # The original pupil is under 18 all year: 12 x $575.
        ("pupil", True, 6_900.0000),
    ]
    names, written, expected = zip(*homes[::order])
    np.testing.assert_array_equal(grants(names, written).astype(np.float64), expected)
