"""Full-time study beside recorded months of high school in Montana TANF.

At 18 only full-time high school or equivalent training makes a student a child
(ARM 37.78.103(35)). Where months of part-time high school are recorded, the
yearly full-time entry can stand for any study. It shows training only if the
student's own K-12 entry is false. A parent and a student get $575 a month in
2026, less other income.
"""

import numpy as np
import pytest

from policyengine_us import Simulation

SCHOOL = "mt_tanf_school_attendance"
TRAINING = "mt_tanf_full_time_equivalent_training"
STUDENT = {
    "age": 18,
    "is_related_to_head_or_spouse": True,
    "is_tax_unit_dependent": True,
    "is_in_secondary_school": True,
    "is_full_time_student": True,
    SCHOOL: "ATTENDING",
}


def by_month(before, after, change):
    """One value for each month of 2026 before the change and another from then on."""
    return {f"2026-{m:02}": before if m < change else after for m in range(1, 13)}


# Full-time high school until August, part-time high school from September.
CUTS_BACK = {SCHOOL: by_month("FULL_TIME_HIGH_SCHOOL", "ATTENDING", 9)}
JULY = {"age": 17.5, "monthly_age": by_month(17, 18, 7), **CUTS_BACK}
SEPTEMBER = {"age": 17.01, "monthly_age": by_month(17, 18, 9), **CUTS_BACK}
OCTOBER = {"2026-10": True}

# Each home: the student's entries, the parent's alimony for the year, the grant.
# K-12 is blank in all but one.
HOMES = {
    # Part-time high school and full-time study that isn't training: $0.
    "no month of training": ({TRAINING: by_month(False, False, 1)}, 0, 0),
    # The same entries stand for college and for any other course: $0.
    "college or another course, not entered": ({}, 0, 0),
    # Training in October alone: $575 - $900 / 12 = $500.
    "October, the rest false": (
        {TRAINING: by_month(False, False, 1) | OCTOBER},
        900,
        500,
    ),
    "October, the rest blank": ({TRAINING: OCTOBER}, 900, 500),
    # Under 18 until August: 8 x $575 = $4,600.
    "18 in September": (SEPTEMBER, 0, 4_600),
    # Under 18 until June, full-time high school in July and August: 8 x $575.
    "18 in July": (JULY, 0, 4_600),
    # Full-time high school until August: 8 x $575.
    "18 all year": (CUTS_BACK, 0, 4_600),
    # The student's own false for K-12, or every month entered: 12 x $575.
    "18 in July, K-12 false": ({**JULY, "is_in_k12_school": False}, 0, 6_900),
    "every month of training": ({TRAINING: by_month(True, True, 1)}, 0, 6_900),
    "the whole year of training, entered once": ({TRAINING: True}, 0, 6_900),
    # No month of high school recorded: training as before, 12 x $575.
    "no high school": ({SCHOOL: "NONE"}, 0, 6_900),
}
# A pupil of 10, with a K-12 entry: 12 x $575.
PUPIL = (
    {"age": 10, "is_in_secondary_school": False, "is_in_k12_school": True},
    0,
    6_900,
)


def simulation(homes):
    people, members = {}, {}
    for n, (entries, alimony, _) in enumerate(homes):
        parent = {"person_id": 2 * n + 1, "age": 41, "alimony_income": alimony}
        student = {"person_id": 2 * n + 2, "parent_1_id": 2 * n + 1}
        members[f"home{n}"] = [f"parent{n}", f"student{n}"]
        people[f"parent{n}"] = parent
        people[f"student{n}"] = student | STUDENT | entries
    people = {
        name: {k: v if isinstance(v, dict) else {2026: v} for k, v in entries.items()}
        for name, entries in people.items()
    }
    situation = {"people": people}
    for group in ("families", "spm_units", "tax_units", "households"):
        situation[group] = {name: {"members": [*who]} for name, who in members.items()}
    for household in situation["households"].values():
        household["state_code"] = {2026: "MT"}
    return Simulation(situation=situation)


def check(homes):
    grants = simulation(homes).calculate("mt_tanf", 2026)
    np.testing.assert_allclose(grants, [grant for _, _, grant in homes])


@pytest.mark.parametrize("home", HOMES)
def test_a_home_alone(home):
    check([HOMES[home]])


@pytest.mark.parametrize("order", [1, -1])
def test_all_homes_beside_a_family_with_a_k12_entry(order):
    check([PUPIL, *HOMES.values()][::order])


@pytest.mark.parametrize("order", [1, -1])
def test_a_program_corrects_an_entered_month(order):
    # October entered as training, then corrected to false: $0 of 12 x $575.
    # The other student's entry for the whole year keeps 12 x $575 = $6,900.
    homes = [({TRAINING: OCTOBER}, 0, 0), ({TRAINING: True}, 0, 6_900)][::order]
    corrected = simulation(homes)
    october = [grant > 0 and member for _, _, grant in homes for member in (0, 1)]
    corrected.set_input(TRAINING, "2026-10", np.array(october, dtype=bool))
    grants = corrected.calculate("mt_tanf", 2026)
    np.testing.assert_allclose(grants, [grant for _, _, grant in homes])
