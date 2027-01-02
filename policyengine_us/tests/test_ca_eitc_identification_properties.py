"""California's CalEITC asks the filer and any spouse for a taxpayer number.

R&TC 17052 follows IRC 32. Section 32(m) asks for a Social Security number,
other than one issued only to get a federally funded benefit. No input says why
a number was issued, so the model counts the numbers that are valid for work
(meets_eitc_identification_requirements). From 2020, R&TC 17052(p) takes any
Social Security number or a federal individual taxpayer identification number
(ITIN). On a joint return both spouses need one: "Do you, and your spouse/RDP if
filing a joint return, have a valid SSN or federal ITIN?" (2020 FTB 3514
instructions and 2024 FTB 3514 booklet, Step 1). The 2019 instructions ask both
for a Social Security number that allows them to work.

FTB doesn't take an ITIN that has expired or been revoked. The model has no
input for that, so every ITIN here is a valid one.

NUMBERS lists the kinds of number the model tells apart. For every pair of them
that a filer and spouse can hold, every kind that a child can hold, and
households drawn by Hypothesis:

1. Through 2019, the filers pass exactly when they meet the model's federal
   rule, which takes only numbers valid for work.
2. From 2020, they pass exactly when each has a Social Security number or an
   ITIN, and then get the CalEITC they would get with numbers valid for work.
3. A filer who loses their number gets no CalEITC, so the loss never raises it.

The same rule decides which children count. Beside a child who counts, one who
doesn't never stops the filers from passing. Every household with children has one
who counts, because a separate rule covers the others: through 2020, former IRC
32(c)(1)(F) refused the credit to filers with qualifying children none of whom
had an accepted number.

The filers are 35 and have only wages, below the income limit, so nothing but
their numbers can make them ineligible. Everyone has a has_tin entry, which keeps
Core from filling in its default, true.
"""

import numpy as np
import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

NUMBERS = {
    "citizen_ssn": {"ssn_card_type": "CITIZEN", "has_tin": True},
    "green_card_ssn": {
        "ssn_card_type": "OTHER_NON_CITIZEN",
        "immigration_status": "LEGAL_PERMANENT_RESIDENT",
        "has_tin": True,
    },
    "work_permit_ssn": {"ssn_card_type": "NON_CITIZEN_VALID_EAD", "has_tin": True},
    "nonwork_ssn": {"ssn_card_type": "OTHER_NON_CITIZEN", "has_tin": True},
    "itin": {"ssn_card_type": "NONE", "has_tin": True},
    "none": {"ssn_card_type": "NONE", "has_tin": False},
}
VALID_FOR_WORK = {"citizen_ssn", "green_card_ssn", "work_permit_ssn"}
# The filers' numbers as drawn, and three changes to them. A filer without a
# spouse loses their number in both of the last two.
VARIANTS = ("as_drawn", "valid_for_work", "head_lost", "spouse_lost")
OUTPUTS = (
    "ca_eitc",
    "ca_eitc_child_count",
    "ca_eitc_eligible",
    "filer_meets_eitc_identification_requirements",
)

number = st.sampled_from(sorted(NUMBERS))
household = st.fixed_dictionaries(
    {
        # Each filer's number and wages. A second filer is the spouse.
        "filers": st.lists(
            st.tuples(number, st.integers(1, 12_000)), min_size=1, max_size=2
        ),
        # No children, or a citizen and up to two others.
        "children": st.one_of(
            st.just([]),
            st.lists(number, max_size=2).map(lambda others: ["citizen_ssn", *others]),
        ),
    }
)
EVERY_PAIR = [
    {
        "filers": [(head, 2_000)] + ([(spouse, 1_000)] if spouse else []),
        "children": ["citizen_ssn"],
    }
    for head in NUMBERS
    for spouse in (None, *NUMBERS)
]
EVERY_CHILD = [
    {"filers": [("citizen_ssn", 2_000)], "children": ["citizen_ssn", child]}
    for child in NUMBERS
]


def _filer_numbers(household, variant):
    numbers = [held for held, _ in household["filers"]]
    if variant == "valid_for_work":
        return ["citizen_ssn"] * len(numbers)
    if variant == "head_lost":
        numbers[0] = "none"
    if variant == "spouse_lost":
        numbers[-1] = "none"
    return numbers


def _simulate(year, households):
    """Each output by variant, one value per household."""
    people, tax_units, homes = {}, {}, {}

    def add_person(name, held, **inputs):
        inputs.update(NUMBERS[held])
        people[name] = {variable: {year: value} for variable, value in inputs.items()}

    for variant in VARIANTS:
        for i, drawn in enumerate(households):
            unit = f"{variant}_{i}"
            members = []
            numbers = _filer_numbers(drawn, variant)
            for j, (held, (_, wages)) in enumerate(zip(numbers, drawn["filers"])):
                members.append(f"{unit}_filer_{j}")
                add_person(
                    members[-1],
                    held,
                    age=35,
                    employment_income=wages,
                    is_tax_unit_head=j == 0,
                    is_tax_unit_spouse=j == 1,
                    is_tax_unit_dependent=False,
                )
            for j, held in enumerate(drawn["children"]):
                members.append(f"{unit}_child_{j}")
                add_person(
                    members[-1],
                    held,
                    age=4 + j,
                    is_tax_unit_head=False,
                    is_tax_unit_spouse=False,
                    is_tax_unit_dependent=True,
                )
            if len(numbers) == 2:
                status = "JOINT"
            else:
                status = "HEAD_OF_HOUSEHOLD" if drawn["children"] else "SINGLE"
            tax_units[unit] = {"members": members, "filing_status": {year: status}}
            homes[unit] = {"members": members, "state_code": {year: "CA"}}
    simulation = Simulation(
        situation={"people": people, "tax_units": tax_units, "households": homes}
    )
    return {
        output: dict(
            zip(
                VARIANTS,
                np.asarray(simulation.calculate(output, year)).reshape(
                    len(VARIANTS), len(households)
                ),
            )
        )
        for output in OUTPUTS
    }


@pytest.mark.parametrize("year", [2019, 2020, 2024])
@settings(
    max_examples=4,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(households=st.lists(household, min_size=1, max_size=10))
@example(households=EVERY_PAIR + EVERY_CHILD)
def test_filer_and_spouse_need_an_accepted_number(year, households):
    results = _simulate(year, households)
    credit = results["ca_eitc"]
    eligible = results["ca_eitc_eligible"]
    federal = results["filer_meets_eitc_identification_requirements"]

    # Worked out from the numbers entered, not from the model.
    accepted = VALID_FOR_WORK if year < 2020 else set(NUMBERS) - {"none"}
    held = [set(_filer_numbers(drawn, "as_drawn")) for drawn in households]
    all_valid_for_work = np.array([numbers <= VALID_FOR_WORK for numbers in held])
    passes = np.array([numbers <= accepted for numbers in held])
    children = [
        sum(child in accepted for child in drawn["children"]) for drawn in households
    ]

    np.testing.assert_array_equal(federal["as_drawn"], all_valid_for_work)
    np.testing.assert_array_equal(eligible["as_drawn"], passes)
    for variant in VARIANTS:
        np.testing.assert_array_equal(results["ca_eitc_child_count"][variant], children)
    # Everyone has wages, so a filer who passes gets a credit.
    assert eligible["valid_for_work"].all()
    assert (credit["valid_for_work"] > 0).all()
    np.testing.assert_allclose(
        credit["as_drawn"], np.where(passes, credit["valid_for_work"], 0), atol=0.01
    )

    for lost in ("head_lost", "spouse_lost"):
        assert not eligible[lost].any()
        assert (credit[lost] == 0).all()
        assert (credit[lost] <= credit["as_drawn"]).all()


_LIVED_APART = "eitc_spouses_lived_apart_last_six_months"


def _separate_parents(answers, *, federal=False):
    """One independent return and home per parent and three-year-old."""
    people, units, homes = {}, {}, {}
    for i, (apart, separated, agreement) in enumerate(answers):
        head, child = f"parent{i}", f"child{i}"
        people[head] = {
            "age": {2025: 35},
            "employment_income": {2025: 10_046},
            "is_separated": {2025: separated},
        }
        people[child] = {"age": {2025: 3}}
        unit = {
            "members": [head, child],
            "filing_status": {2025: "SEPARATE" if federal else "SINGLE"},
            "eitc_legal_separation_and_apart_at_year_end": {2025: agreement},
        }
        if not federal:
            unit["ca_separate_return"] = {2025: "PARTNER_METHOD_UNKNOWN"}
        if apart is not None:
            unit[_LIVED_APART] = {2025: apart}
        units[f"return{i}"] = unit
        homes[f"home{i}"] = {"members": [head, child], "state_code": {2025: "CA"}}
    return Simulation(
        situation={"people": people, "tax_units": units, "households": homes}
    )


def _check_parent_credits(simulation, allowed):
    # FTB 3514: (2 × $6,998 - $10,025.50) × 0.289 = $1,147.4745.
    earned = simulation.calculate("ca_eitc", 2025)
    young = simulation.calculate("ca_yctc", 2025)
    np.testing.assert_array_equal(earned, np.where(allowed, 1_147, 0))
    np.testing.assert_array_equal(young, np.where(allowed, 1_189, 0))
    np.testing.assert_array_equal(earned + young, np.where(allowed, 2_336, 0))


@pytest.mark.parametrize("answers", [(None, False, True), (None, False), (None,)])
def test_california_separate_return_replaces_every_answer(answers):
    # The second case writes exactly the booleans Core stored originally.
    original = _separate_parents([(value, False, False) for value in answers])
    sibling = original.get_branch("unchanged")
    changed = original.get_branch("changed")
    replacement = np.zeros(len(answers), dtype=bool)
    changed.set_input(_LIVED_APART, 2025, replacement)
    inherited = changed.get_branch("inherited")
    _check_parent_credits(changed, replacement)
    _check_parent_credits(inherited, replacement)
    _check_parent_credits(sibling, [value is not False for value in answers])
    _check_parent_credits(original, [value is not False for value in answers])
    original.set_input(_LIVED_APART, 2025, replacement)
    # Core automatically invalidates dependent calculations only on branches.
    original.drop_computed_arrays()
    _check_parent_credits(original, replacement)


def test_federal_separate_return_requires_a_separation_route():
    # A neighbor's explicit false must not mask the second parent's default.
    parents = _separate_parents(
        [(None, False, False), (None, True, False), (False, False, True)],
        federal=True,
    )
    _check_parent_credits(parents, [False, True, True])
