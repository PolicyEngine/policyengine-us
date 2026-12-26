"""California's CalEITC asks the filer and any spouse for a taxpayer number.

R&TC 17052 follows IRC 32, and 32(m) asks for a Social Security number that is
valid for work. From 2020, R&TC 17052(p) takes any Social Security number or an
individual taxpayer identification number (ITIN). On a joint return both
spouses need one: "Do you, and your spouse/RDP if filing a joint return, have a
valid SSN or federal ITIN?" (2020 FTB 3514 instructions and 2024 FTB 3514
booklet, Step 1; the 2019 instructions ask both for a number valid for work).

For every pair of numbers that a filer and spouse can hold, and for households
drawn by Hypothesis:

1. Through 2019, the filers pass exactly when they meet the federal rule, which
   takes only numbers valid for work.
2. From 2020, they pass exactly when each has a number of any kind, and then get
   the CalEITC they would get with numbers valid for work.
3. A filer who loses their number gets no CalEITC, so the loss never raises it.

Children's numbers vary too. They set the child count and never decide whether
the filers pass. The filers are 35 and have only wages, below the income limit,
so nothing but their numbers can make them ineligible. Everyone has a has_tin
entry, which keeps Core from filling in its default, true.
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
    "nonwork_ssn": {"ssn_card_type": "OTHER_NON_CITIZEN", "has_tin": True},
    "itin": {"ssn_card_type": "NONE", "has_tin": True},
    "none": {"ssn_card_type": "NONE", "has_tin": False},
}
VALID_FOR_WORK = {"citizen_ssn", "green_card_ssn"}
VARIANTS = ("as_drawn", "valid_for_work", "one_lost")
OUTPUTS = (
    "ca_eitc",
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
        "children": st.lists(number, max_size=3),
        # Which filer loses their number in the "one_lost" variant.
        "loser": st.integers(0, 1),
    }
)
EVERY_PAIR = [
    {
        "filers": [(head, 2_000)] + ([(spouse, 1_000)] if spouse else []),
        "children": ["citizen_ssn"],
        "loser": i % 2,
    }
    for i, (head, spouse) in enumerate(
        (head, spouse) for head in NUMBERS for spouse in (None, *NUMBERS)
    )
]


def _filer_numbers(household, variant):
    numbers = [held for held, _ in household["filers"]]
    if variant == "valid_for_work":
        return ["citizen_ssn"] * len(numbers)
    if variant == "one_lost":
        numbers[household["loser"] % len(numbers)] = "none"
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
@example(households=EVERY_PAIR)
def test_filer_and_spouse_need_an_accepted_number(year, households):
    results = _simulate(year, households)
    credit = results["ca_eitc"]
    eligible = results["ca_eitc_eligible"]
    federal = results["filer_meets_eitc_identification_requirements"]

    # Worked out from the numbers entered, not from the model.
    held = [set(_filer_numbers(drawn, "as_drawn")) for drawn in households]
    all_valid_for_work = np.array([numbers <= VALID_FOR_WORK for numbers in held])
    all_have_one = np.array(["none" not in numbers for numbers in held])
    passes = all_valid_for_work if year < 2020 else all_have_one

    np.testing.assert_array_equal(federal["as_drawn"], all_valid_for_work)
    np.testing.assert_array_equal(eligible["as_drawn"], passes)
    # Everyone has wages, so a filer who passes gets a credit.
    assert eligible["valid_for_work"].all()
    assert (credit["valid_for_work"] > 0).all()
    np.testing.assert_allclose(
        credit["as_drawn"], np.where(passes, credit["valid_for_work"], 0), atol=0.01
    )

    assert not eligible["one_lost"].any()
    assert (credit["one_lost"] == 0).all()
    assert (credit["one_lost"] <= credit["as_drawn"]).all()
