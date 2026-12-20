"""Regression tests for section 199A(i) active QBI minimum reforms and branches."""

import numpy as np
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


def test_pass_through_abolition_does_not_create_fictitious_active_qbi():
    abolition = Reform.from_dict(
        {"gov.abolitions.partnership_s_corp_income": {"2026-01-01.2100-12-31": True}},
        country_id="us",
    )
    sim = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {2026: 40},
                    "employment_income": {2026: 60_000},
                    "partnership_income": {2026: -1_000},
                    "passive_partnership_s_corp_income": {2026: -1_000},
                    "rental_income": {2026: 1_000},
                    "rental_income_would_be_qualified": {2026: False},
                }
            },
            "households": {"h1": {"members": ["p1"], "state_code": {2026: "TX"}}},
        },
        reform=abolition,
    )
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0)


def test_supplying_unchanged_calculated_qbi_preserves_mixed_sstb_minimum():
    base = {
        "people": {
            "p1": {
                "age": {2026: 40},
                "employment_income": {2026: 300_000},
                "self_employment_income": {2026: 1_050},
                "sstb_self_employment_income": {2026: 1_000},
                "partnership_income": {2026: 900},
                "passive_partnership_s_corp_income": {2026: 900},
            }
        },
        "households": {"h1": {"members": ["p1"], "state_code": {2026: "TX"}}},
    }
    sim = Simulation(situation=base)
    calc_qbi = float(sim.calculate("qualified_business_income", 2026)[0])
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    supplied = {
        "people": {
            "p1": {
                **base["people"]["p1"],
                "qualified_business_income": {2026: calc_qbi},
            }
        },
        "households": base["households"],
    }
    sim_supplied = Simulation(situation=supplied)
    assert sim_supplied.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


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


@pytest.mark.parametrize(
    "extra_inputs",
    [
        {"owners_draw_subsets_are_disjoint": {2027: True}},
        {"owners_draw_passive_se_overlap": {2027: 0}},
    ],
)
def test_owners_draw_honors_disjoint_and_zero_overlap(extra_inputs):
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
                    "partnership_income": {2027: 1_080},
                    "partnership_self_employment_net_earnings": {2027: 1_080},
                    "s_corp_income": {2027: 500},
                    "passive_partnership_s_corp_income": {2027: 500},
                    **extra_inputs,
                }
            },
            "households": {"h1": {"members": ["p1"], "state_code": {2027: "TX"}}},
        },
        reform=(create_owners_draw(), od_params),
    )
    assert sim.calculate("qualified_business_income_deduction", 2027)[
        0
    ] == pytest.approx(300.74, abs=0.05)


def test_owners_draw_passive_draw_tax_excluded_when_material_participation_off():
    od_params = Reform.from_dict(
        {
            "gov.contrib.ssa.owners_draw.in_effect": {"2027-01-01.2100-12-31": True},
            "gov.contrib.ssa.owners_draw.start_year": {"2027-01-01.2100-12-31": 2027},
            "gov.contrib.ssa.owners_draw.phase_in_years": {"2027-01-01.2100-12-31": 1},
            "gov.contrib.ssa.owners_draw.half_seca_deduction": {
                "2027-01-01.2100-12-31": True
            },
            "gov.contrib.ssa.owners_draw.material_participation_only": {
                "2027-01-01.2100-12-31": False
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
                    "self_employment_income": {2027: 1_110},
                    "s_corp_income": {2027: 500},
                    "passive_partnership_s_corp_income": {2027: 500},
                }
            },
            "households": {"h1": {"members": ["p1"], "state_code": {2027: "TX"}}},
        },
        reform=(create_owners_draw(), od_params),
    )
    assert sim.calculate("qualified_business_income_deduction", 2027)[
        0
    ] == pytest.approx(415.0, abs=0.5)


def test_dependent_only_overlap_axis_does_not_alter_filer_deduction():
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
                "dep": {"age": {2026: 10}},
            },
            "tax_units": {"tu1": {"members": ["filer", "dep"]}},
            "households": {
                "h1": {"members": ["filer", "dep"], "state_code": {2026: "TX"}}
            },
            "axes": [
                [
                    {
                        "name": "eitc_passive_income_also_in_earned_income",
                        "min": 0,
                        "max": 1,
                        "count": 2,
                        "period": 2026,
                        "index": 1,
                    }
                ]
            ],
        }
    )
    np.testing.assert_allclose(
        sim.calculate("qualified_business_income_deduction", 2026),
        [400.0, 400.0],
        atol=0.01,
    )


def test_branch_and_root_overlap_override_independent_of_calculation_order():
    situation = {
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
        "households": {"h1": {"members": ["filer", "dep"], "state_code": {2026: "TX"}}},
    }
    # Branch override before parent calculates
    sim1 = Simulation(situation=situation)
    branch1 = sim1.get_branch("explicit_zero_overlap")
    branch1.set_input("eitc_passive_income_also_in_earned_income", 2026, [0, 0])
    assert branch1.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(385.87, abs=0.01)
    assert sim1.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # Branch and root overrides after parent already calculated
    sim2 = Simulation(situation=situation)
    assert sim2.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)
    branch2 = sim2.get_branch("explicit_zero_after_calc")
    branch2.set_input("eitc_passive_income_also_in_earned_income", 2026, [0, 0])
    assert branch2.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(385.87, abs=0.01)
    assert sim2.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    sim2.set_input("eitc_passive_income_also_in_earned_income", 2026, [0, 0])
    assert sim2.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(385.87, abs=0.01)
