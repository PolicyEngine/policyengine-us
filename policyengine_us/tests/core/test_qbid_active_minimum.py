"""Regression tests for section 199A(i) active QBI minimum reforms and branches."""

import pytest

from policyengine_core.reforms import Reform
from policyengine_us import Simulation
from policyengine_us.reforms.ssa.owners_draw import create_owners_draw


def test_qbi_abolition_reform_blocks_active_minimum_reconstruction():
    abolition = Reform.from_dict(
        {"gov.abolitions.qualified_business_income": {"2026-01-01.2100-12-31": True}},
        country_id="us",
    )
    sim = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2026: 40},
                    "employment_income": {2026: 60_000},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 100},
                    "passive_partnership_s_corp_income": {2026: 100},
                }
            },
            "households": {"h1": {"members": ["p1"], "state_code": {2026: "TX"}}},
        },
        reform=abolition,
    )
    assert sim.calculate("qualified_business_income", 2026)[0] == pytest.approx(0.0)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0)


def test_owners_draw_reform_allocates_active_se_tax_to_draw_profits():
    od_params = Reform.from_dict(
        {
            "gov.contrib.ssa.owners_draw.in_effect": {"2027-01-01.2100-12-31": True},
            "gov.contrib.ssa.owners_draw.start_year": {"2027-01-01.2100-12-31": 2027},
            "gov.contrib.ssa.owners_draw.phase_in_years": {"2027-01-01.2100-12-31": 1},
            "gov.contrib.ssa.owners_draw.half_seca_deduction": {
                "2027-01-01.2100-12-31": True
            },
        },
        country_id="us",
    )
    sim = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2027: 40},
                    "employment_income": {2027: 60_000},
                    "s_corp_income": {2027: 1_030},
                    "partnership_income": {2027: 500},
                    "partnership_self_employment_net_earnings": {2027: 500},
                    "passive_partnership_s_corp_income": {2027: 500},
                    "eitc_passive_income_also_in_earned_income": {2027: 500},
                    "owners_draw_passive_se_overlap": {2027: 500},
                }
            },
            "households": {"h1": {"members": ["p1"], "state_code": {2027: "TX"}}},
        },
        reform=(create_owners_draw(), od_params),
    )
    assert sim.calculate("qualified_business_income_deduction", 2027)[
        0
    ] == pytest.approx(287.14, abs=0.05)


def test_branch_overlap_override_isolated_from_parent():
    sim = Simulation(
        situation={
            "people": {
                "filer": {
                    "age": {2026: 40},
                    "employment_income": {2026: 60_000},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 1_000},
                    "partnership_self_employment_net_earnings": {2026: 1_000},
                    "passive_partnership_s_corp_income": {2026: 1_000},
                },
                "dep": {
                    "age": {2026: 10},
                    "eitc_passive_income_also_in_earned_income": {2026: 0},
                },
            },
            "tax_units": {"tu1": {"members": ["filer", "dep"]}},
            "households": {
                "h1": {"members": ["filer", "dep"], "state_code": {2026: "TX"}}
            },
        }
    )
    branch = sim.get_branch("explicit_zero_overlap")
    branch.set_input("eitc_passive_income_also_in_earned_income", 2026, [0, 0])
    assert branch.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(385.87, abs=0.01)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)
