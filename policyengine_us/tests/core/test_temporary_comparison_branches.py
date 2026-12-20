"""Verify VA/NY temporary comparison branches are released and results match."""

import numpy as np
import pytest

from policyengine_us import Simulation


def _all_branch_names(sim):
    names = set()
    stack = [sim]
    while stack:
        cur = stack.pop()
        for name, child in cur.branches.items():
            names.add(name)
            stack.append(child)
    return names


def test_va_eitc_or_low_income_choice_releases_comparison_branches():
    situation = {
        "people": {
            "a": {
                "age": {"2026": 66},
                "employment_income": {"2026": 15_000},
            }
        },
        "households": {"h": {"members": ["a"], "state_code": {"2026": "VA"}}},
    }
    sim = Simulation(situation=situation)
    tax = sim.calculate("va_income_tax", 2026)
    branch_names = _all_branch_names(sim)
    assert "va_claims_eitc_or_low_income_credit" not in branch_names
    assert "va_forgoes_eitc_or_low_income_credit" not in branch_names

    ro_sim = Simulation(situation=situation)
    ro_sim.make_read_only()
    assert ro_sim.calculate("va_income_tax", 2026) == pytest.approx(tax)


def test_ny_itemizes_releases_comparison_branches_post_and_pre_2018():
    for year in (2026, 2017):
        yr = str(year)
        situation = {
            "people": {
                "a": {
                    "age": {yr: 30},
                    "employment_income": {yr: 60_000},
                    "charitable_cash_donations": {yr: 20_000},
                }
            },
            "tax_units": {
                "tu": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {yr: 10_000},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {yr: "NY"}}},
        }
        sim = Simulation(situation=situation)
        tax = sim.calculate("ny_income_tax", year)
        branch_names = _all_branch_names(sim)
        assert "ny_itemizing" not in branch_names
        assert "ny_not_itemizing" not in branch_names

        ro_sim = Simulation(situation=situation)
        ro_sim.make_read_only()
        assert ro_sim.calculate("ny_income_tax", year) == pytest.approx(tax)


def test_medicaid_medically_needy_parental_deeming_matches_with_and_without_recipients():
    # Household without any blind/disabled child in a parent-interest-counting state
    sim_empty = Simulation(
        situation={
            "people": {
                "a": {"age": {"2026": 40}, "employment_income": {"2026": 12_000}}
            },
            "households": {"h": {"members": ["a"], "state_code": {"2026": "CA"}}},
        }
    )
    assert np.isfinite(
        sim_empty.calculate(
            "medicaid_medically_needy_ssi_countable_income_monthly", "2026-01"
        )
    ).all()

    # Household with a disabled child in IL (counts parent interest/dividends)
    sim_il = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {"2026": 40},
                    "is_parent": {"2026": True},
                    "ssi_earned_income": {"2026": 36_000},
                    "taxable_interest_income": {"2026": 60},
                    "qualified_dividend_income": {"2026": 60},
                },
                "child": {
                    "age": {"2026": 9},
                    "is_ssi_disabled": {"2026": True},
                },
            },
            "marital_units": {
                "m1": {"members": ["parent"]},
                "m2": {"members": ["child"]},
            },
            "tax_units": {"tu": {"members": ["parent", "child"]}},
            "households": {
                "h": {"members": ["parent", "child"], "state_code": {"2026": "IL"}}
            },
        }
    )
    val = sim_il.calculate(
        "medicaid_medically_needy_ssi_countable_income_monthly", "2026-01"
    )
    assert val[1] > 0
