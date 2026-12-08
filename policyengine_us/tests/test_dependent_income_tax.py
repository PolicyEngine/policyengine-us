"""Property and invariant tests for dependent_income_tax and Kiddie Tax (IRC 1(g))."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation


def _ak_family_situation(
    parent_wages, child_pfd, child_wages=0, child_age=10, year=2027
):
    return {
        "people": {
            "parent": {
                "age": {year: 40},
                "employment_income": {year: parent_wages},
                "ak_permanent_fund_dividend": {year: 0},
                "is_tax_unit_head": {year: True},
            },
            "child": {
                "age": {year: child_age},
                "employment_income": {year: child_wages},
                "ak_permanent_fund_dividend": {year: child_pfd},
                "is_tax_unit_dependent": {year: True},
            },
        },
        "tax_units": {"tu": {"members": ["parent", "child"]}},
        "spm_units": {"spm": {"members": ["parent", "child"]}},
        "households": {
            "hh": {"members": ["parent", "child"], "state_code": {year: "AK"}}
        },
    }


@settings(max_examples=8, deadline=None)
@given(
    parent_wages=st.integers(min_value=0, max_value=300_000),
    pfd_low=st.integers(min_value=0, max_value=3_000),
    pfd_delta=st.integers(min_value=0, max_value=3_000),
)
def test_dependent_income_tax_monotone_and_reconciles_household_and_spm(
    parent_wages, pfd_low, pfd_delta
):
    year = 2027
    s1 = Simulation(situation=_ak_family_situation(parent_wages, pfd_low, year=year))
    s2 = Simulation(
        situation=_ak_family_situation(parent_wages, pfd_low + pfd_delta, year=year)
    )

    dep_tax_1 = s1.calculate("dependent_income_tax", year)
    dep_tax_2 = s2.calculate("dependent_income_tax", year)

    # Non-dependent parent always owes $0 dependent_income_tax.
    assert float(dep_tax_1[0]) == 0.0
    assert float(dep_tax_2[0]) == 0.0

    # Child's tax is non-negative and non-decreasing in PFD.
    assert float(dep_tax_1[1]) >= 0.0
    assert float(dep_tax_2[1]) >= float(dep_tax_1[1]) - 1e-6

    # Child's tax never exceeds the PFD itself.
    assert float(dep_tax_2[1]) <= pfd_low + pfd_delta + 1e-6

    # spm_unit_federal_tax equals parent income_tax plus child dependent_income_tax.
    inc_tax_2 = float(s2.calculate("income_tax", year)[0])
    spm_fed_2 = float(s2.calculate("spm_unit_federal_tax", year)[0])
    assert spm_fed_2 == pytest.approx(inc_tax_2 + float(dep_tax_2[1]), abs=0.01)

    # household_tax_before_refundable_credits includes dependent_income_tax alongside parent tax.
    hh_tax_brc_2 = float(
        s2.calculate("household_tax_before_refundable_credits", year)[0]
    )
    inc_tax_brc_2 = float(s2.calculate("income_tax_before_refundable_credits", year)[0])
    emp_pr_2 = float(s2.calculate("employee_payroll_tax", year).sum())
    assert hh_tax_brc_2 == pytest.approx(
        inc_tax_brc_2 + float(dep_tax_2[1]) + emp_pr_2, abs=0.01
    )
