"""Cross-household child care invariants beyond the posted limits in YAML.

Enrollment cannot disqualify a passing applicant. Ohio's programs are
mutually exclusive and Nevada caps family fees and family size.
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation


def simulate(
    state, month, families, income_variable, spm=None, person=None, household=None
):
    """Build one simulation with a separate household per (size, monthly income)."""
    year = int(month[:4])
    people, tax_units, spm_units, family_units, households = {}, {}, {}, {}, {}
    marital_units = {}
    for index, (size, income) in enumerate(families):
        members = [f"person_{index}_{slot}" for slot in range(size)]
        for slot, member in enumerate(members):
            people[member] = {
                "age": {year: 30 if slot == 0 else 5},
                "immigration_status": {year: "CITIZEN"},
                "weekly_hours_worked_before_lsr": {year: 40 if slot == 0 else 0},
            }
            people[member].update(person(index, slot) if person else {})
            # Without explicit marital units, every person would share one.
            marital_units[f"marital_{index}_{slot}"] = {"members": [member]}
        income_input = (
            {year: income * 12}
            if income_variable == "nv_ccdp_countable_income"
            else {month: income}
        )
        spm_units[f"spm_{index}"] = {
            "members": members,
            income_variable: income_input,
            **(spm(index) if spm else {}),
        }
        tax_units[f"tax_{index}"] = {"members": members}
        family_units[f"family_{index}"] = {"members": members}
        households[f"household_{index}"] = {
            "members": members,
            "state_code": {year: state},
            **(household(index) if household else {}),
        }
    return Simulation(
        situation={
            "people": people,
            "tax_units": tax_units,
            "spm_units": spm_units,
            "families": family_units,
            "marital_units": marital_units,
            "households": households,
        }
    )


def passes(test, month, families):
    """Run an income test for (size, monthly income) families."""

    def enrolled(_):
        return {test.enrolled_variable: {month: True}}

    spm = enrolled if test.enrolled_variable and test.enrolled else None
    simulation = simulate(test.state, month, families, test.income, spm=spm)
    return simulation.calculate(test.eligible, month).astype(bool)


@dataclass(frozen=True)
class Program:
    state: str
    eligible: str
    income: str
    enrolled_variable: Optional[str] = None
    enrolled: bool = False


AL = Program(
    "AL", "al_ccsp_income_eligible", "al_ccsp_countable_income", "al_ccsp_enrolled"
)
AL_ENROLLED = Program(
    "AL",
    "al_ccsp_income_eligible",
    "al_ccsp_countable_income",
    "al_ccsp_enrolled",
    True,
)
ID = Program(
    "ID", "id_iccp_income_eligible", "id_iccp_countable_income", "id_iccp_enrolled"
)
IN = Program(
    "IN", "in_ccdf_income_eligible", "in_ccdf_countable_income", "is_in_ccdf_enrolled"
)
IN_ENROLLED = Program(
    "IN",
    "in_ccdf_income_eligible",
    "in_ccdf_countable_income",
    "is_in_ccdf_enrolled",
    True,
)
MO = Program(
    "MO", "mo_ccs_income_eligible", "mo_ccs_adjusted_income", "mo_ccs_enrolled"
)
MO_ENROLLED = Program(
    "MO", "mo_ccs_income_eligible", "mo_ccs_adjusted_income", "mo_ccs_enrolled", True
)
MT = Program(
    "MT", "mt_ccap_income_eligible", "mt_ccap_countable_income", "mt_ccap_enrolled"
)
MT_ENROLLED = Program(
    "MT",
    "mt_ccap_income_eligible",
    "mt_ccap_countable_income",
    "mt_ccap_enrolled",
    True,
)
NV = Program(
    "NV", "nv_ccdp_income_eligible", "nv_ccdp_countable_income", "nv_ccdp_enrolled"
)
NV_ENROLLED = Program(
    "NV",
    "nv_ccdp_income_eligible",
    "nv_ccdp_countable_income",
    "nv_ccdp_enrolled",
    True,
)
OH = Program(
    "OH", "oh_ccap_income_eligible", "oh_ccap_countable_income", "oh_ccap_enrolled"
)
MD = Program(
    "MD", "md_ccs_income_eligible", "md_ccs_countable_income", "md_ccs_enrolled"
)
MD_ENROLLED = Program(
    "MD",
    "md_ccs_income_eligible",
    "md_ccs_countable_income",
    "md_ccs_enrolled",
    True,
)


def families_up_to(max_size, max_income):
    """Twenty (size, monthly income) families."""
    return st.lists(
        st.tuples(
            st.integers(min_value=1, max_value=max_size),
            st.integers(min_value=0, max_value=max_income),
        ),
        min_size=20,
        max_size=20,
    )


SMALL_FAMILIES = families_up_to(6, 12_000)


ENROLLMENT_PAIRS = [
    (AL, AL_ENROLLED, "2026-06"),
    (AL, AL_ENROLLED, "2026-01"),
    (
        ID,
        Program(
            "ID",
            "id_iccp_income_eligible",
            "id_iccp_countable_income",
            "id_iccp_enrolled",
            True,
        ),
        "2026-01",
    ),
    (IN, IN_ENROLLED, "2026-05"),
    (MO, MO_ENROLLED, "2026-07"),
    (MT, MT_ENROLLED, "2026-03"),
    (NV, NV_ENROLLED, "2024-10"),
    (NV, NV_ENROLLED, "2022-07"),
    (NV, NV_ENROLLED, "2019-06"),
    (
        OH,
        Program(
            "OH",
            "oh_ccap_income_eligible",
            "oh_ccap_countable_income",
            "oh_ccap_enrolled",
            True,
        ),
        "2026-10",
    ),
    # Maryland's continuation scale moved to the federal fiscal 2025 median eight
    # months before the initial scale did.
    (MD, MD_ENROLLED, "2024-05"),
    (MD, MD_ENROLLED, "2024-11"),
    (MD, MD_ENROLLED, "2026-03"),
]


@pytest.mark.parametrize(
    "new, enrolled, month",
    ENROLLMENT_PAIRS,
    ids=lambda value: value.state if isinstance(value, Program) else str(value),
)
def test_new_applicant_who_passes_also_passes_when_enrolled(new, enrolled, month):
    @settings(max_examples=2, deadline=None, derandomize=True)
    @given(families=SMALL_FAMILIES)
    def check(families):
        passes_new = passes(new, month, families)
        passes_enrolled = passes(enrolled, month, families)
        assert not (passes_new & ~passes_enrolled).any()

    check()


OHIO_MONTHS = ["2025-11", "2026-01", "2026-10", "2026-11"]


def ohio_family_results(month, cases, charges=None, homeless=None):
    """Run Ohio for families whose children are 2 and in center care.

    Each child's provider charges charges[index] a year ($24,000 unless given), and
    homeless[index] marks a homeless household.
    """
    year = int(month[:4])

    def person(index, slot):
        if slot == 0:
            return {}
        return {
            "age": {year: 2},
            "childcare_hours_per_week": {year: 40},
            "oh_ccap_provider_type": {month: "CENTER"},
            "pre_subsidy_childcare_expenses": {
                year: charges[index] if charges else 24_000
            },
        }

    def household(index):
        return {"is_homeless": {year: homeless[index]}} if homeless else {}

    simulation = simulate(
        "OH",
        month,
        cases,
        "oh_ccap_countable_income",
        person=person,
        household=household,
    )
    return {
        variable: simulation.calculate(variable, month)
        for variable in [
            "oh_ccap",
            "oh_ccvp",
            "oh_ccap_income_eligible",
            "oh_ccvp_eligible",
        ]
    }


@pytest.mark.parametrize("month", OHIO_MONTHS)
def test_ohio_voucher_stays_apart_from_publicly_funded_child_care(month):
    # Each child's provider charges $300 a month, under every voucher rate, or
    # $2,000, over them. Homeless families qualify for Publicly Funded Child Care
    # without its income test.
    families = [
        (size, income, annual_charge, homeless)
        for size in (2, 3, 4)
        for income in range(1_500, 9_500, 250)
        for annual_charge in (3_600, 24_000)
        for homeless in (False, True)
    ]
    results = ohio_family_results(
        month,
        [(size, income) for size, income, _, _ in families],
        charges=[annual_charge for _, _, annual_charge, _ in families],
        homeless=[homeless for _, _, _, homeless in families],
    )
    voucher = results["oh_ccvp"]
    publicly_funded = results["oh_ccap"]
    charge = np.array(
        [(size - 1) * annual_charge / 12 for size, _, annual_charge, _ in families]
    )
    homeless = np.array([homeless for _, _, _, homeless in families])
    # Exclusive: a family drawing the voucher draws nothing from the other program.
    assert not ((voucher > 0) & (publicly_funded > 0)).any()
    # The voucher never pays more than the family's charge...
    assert (voucher <= charge + 0.01).all()
    # ...and the charge sets the payment for some families, so the bound binds.
    assert ((voucher > 0) & (np.abs(voucher - charge) < 0.01)).any()
    # Homeless families draw Publicly Funded Child Care at any income, so none draws
    # the voucher, and some over that program's intake limit draw it.
    assert not (voucher[homeless] > 0).any()
    over_intake_limit = ~results["oh_ccap_income_eligible"].astype(bool)
    assert ((publicly_funded > 0) & homeless & over_intake_limit).any()
    # The voucher pays in some months of this range, so the checks above bind.
    assert (voucher > 0).any()
    # Only families over the intake limit qualify.
    assert not (
        results["oh_ccvp_eligible"].astype(bool)
        & results["oh_ccap_income_eligible"].astype(bool)
    ).any()


@pytest.mark.parametrize("month", ["2026-01", "2026-10"])
def test_ohio_income_tests_together_are_monotonic(month):
    incomes = list(range(0, 12_000, 150))
    cases = [(3, income) for income in incomes]
    results = ohio_family_results(month, cases)
    either = results["oh_ccap_income_eligible"].astype(bool) | results[
        "oh_ccvp_eligible"
    ].astype(bool)
    # Once a family fails both tests, every higher income fails both.
    assert (np.diff(either.astype(int)) <= 0).all()


def test_ohio_voucher_test_alone_is_not_monotonic_by_design():
    # Intended violation, minimized: the same family fails the voucher at $3,221 (it
    # belongs to Publicly Funded Child Care) and passes at $3,222.
    results = ohio_family_results("2026-01", [(3, 3_221), (3, 3_222)])
    assert results["oh_ccvp_eligible"].astype(bool).tolist() == [False, True]


def test_nevada_copay_stays_within_seven_percent_of_income():
    month = "2024-06"
    cases = [
        (size, income)
        for size in (1, 2, 3, 4, 5, 8, 14)
        for income in range(0, 9_000, 300)
    ]
    simulation = simulate("NV", month, cases, "nv_ccdp_countable_income")
    copay = simulation.calculate("nv_ccdp_copay", month)
    income = np.array([income for _, income in cases], dtype=float)
    assert (copay <= income * 0.07 + 0.01).all()
    # The schedule charges something in this range, so the bound binds.
    assert (copay > 0).any()


def test_nevada_copay_uses_the_fourteen_person_column_above_fourteen():
    month = "2024-06"
    cases = [
        (size, income) for income in range(0, 12_000, 400) for size in (14, 15, 18)
    ]
    simulation = simulate("NV", month, cases, "nv_ccdp_countable_income")
    copay = simulation.calculate("nv_ccdp_copay", month).reshape(-1, 3)
    # The copay depends on income and the column, so equal incomes give equal copays.
    assert (copay[:, 1] == copay[:, 0]).all()
    assert (copay[:, 2] == copay[:, 0]).all()
