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


def test_r4_precision_qualification_sehi_overrides_and_reload():
    """Cover R3 P1s #1-#12: cents normalization, spouse isolation, nonqualified SE, S-corp SEHI, overrides, owners' draw, tuple axes, and dict reload order."""
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    def qbid(sit, year=2026, reform=None):
        return Simulation(situation=sit, reform=reform).calculate(
            "qualified_business_income_deduction", year
        )

    # P1 #1: Fully passive partnership SE with cents ($500.01)
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 500.01},
                    "partnership_self_employment_net_earnings": {2026: 500.01},
                    "passive_partnership_s_corp_income": {2026: 500.01},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )[0] == pytest.approx(400.0, abs=0.01)

    # P1 #2: Joint multi-component spouse without passive activity
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "s_corp_income": {2026: 499.99},
                    "partnership_income": {2026: 100},
                    "passive_partnership_s_corp_income": {2026: 100},
                },
                "b": {
                    "age": {2026: 40},
                    "s_corp_income": {2026: 499.49},
                    "partnership_income": {2026: 0.52},
                },
            },
            "tax_units": {"t": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"]}},
        }
    )[0] == pytest.approx(400.0, abs=0.01)

    # P1 #3: Joint SE-tax attribution when other spouse holds passive income
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 600_000},
                    "s_corp_income": {2026: 1_000},
                    "sstb_self_employment_income": {2026: 1_000},
                },
                "b": {
                    "age": {2026: 40},
                    "partnership_income": {2026: 500},
                    "passive_partnership_s_corp_income": {2026: 500},
                },
            },
            "tax_units": {"t": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"]}},
        }
    )[0] == pytest.approx(400.0, abs=0.01)

    # P1 #4: Nonqualified Schedule C SE tax does not reduce active qualified QBI
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 60_000},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 500},
                    "passive_partnership_s_corp_income": {2026: 500},
                    "self_employment_income": {2026: 1_000},
                    "self_employment_income_would_be_qualified": {2026: False},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )[0] == pytest.approx(400.0, abs=0.01)

    # P1 #5: Active partnership SE does not dilute passive S-corp SEHI share
    for plan in ("S_CORPORATION", "UNSPECIFIED"):
        assert qbid(
            {
                "people": {
                    "a": {
                        "age": {2026: 40},
                        "partnership_income": {2026: 1_100},
                        "partnership_self_employment_net_earnings": {2026: 1_100},
                        "eitc_passive_income_also_in_earned_income": {2026: 0},
                        "s_corp_income": {2026: 500},
                        "passive_partnership_s_corp_income": {2026: 500},
                        "s_corp_shareholder_medicare_wages": {2026: 1_500},
                        "self_employed_health_insurance_ald_person": {2026: 100},
                        "self_employed_health_insurance_plan_business": {2026: plan},
                    }
                },
                "tax_units": {"t": {"members": ["a"]}},
                "households": {"h": {"members": ["a"]}},
            }
        )[0] == pytest.approx(400.0, abs=0.01)

    # P1 #6 & #7: Direct SE-tax ALD cents & one-cent QBI override delta
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "self_employment_income": {2026: 1_076.01},
                    "partnership_income": {2026: 100},
                    "passive_partnership_s_corp_income": {2026: 100},
                    "self_employment_tax_ald_person": {2026: 76.01},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )[0] == pytest.approx(400.0, abs=0.01)

    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "s_corp_income": {2026: 1_000.01},
                    "partnership_income": {2026: 24.06},
                    "passive_partnership_s_corp_income": {2026: 24.06},
                    "qualified_business_income": {2026: 1_024.06},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )[0] == pytest.approx(400.0, abs=0.01)

    # P1 #8: Offsetting gross income components do not trigger no-components override path
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "self_employment_income": {2026: 1_000},
                    "partnership_income": {2026: -1_000},
                    "passive_partnership_s_corp_income": {2026: -1_000},
                    "rental_income": {2026: 1_000},
                    "rental_income_would_be_qualified": {2026: False},
                    "qualified_business_income": {2026: 1},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )[0] == pytest.approx(0.20, abs=0.01)

    # P1 #9 & #10: Owners' draw explicit overlap on net-zero passive and signed partnership SE loss
    reform_od = Reform.from_dict(
        {
            "gov.contrib.ssa.owners_draw.in_effect": {"2027-01-01.2027-12-31": True},
            "gov.contrib.ssa.owners_draw.half_seca_deduction": {
                "2027-01-01.2027-12-31": True
            },
            "gov.contrib.ssa.owners_draw.start_year": {"2027-01-01.2027-12-31": 2027},
            "gov.contrib.ssa.owners_draw.phase_in_years": {"2027-01-01.2027-12-31": 1},
        },
        country_id="us",
    )
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2027: 40},
                    "self_employment_income": {2027: 1_110},
                    "partnership_income": {2027: 500},
                    "partnership_self_employment_net_earnings": {2027: 500},
                    "s_corp_income": {2027: -500},
                    "passive_partnership_s_corp_income": {2027: 0},
                    "owners_draw_passive_se_overlap": {2027: 500},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        },
        year=2027,
        reform=reform_od,
    )[0] == pytest.approx(415.0, abs=1.0)

    reform_od_non_mp = Reform.from_dict(
        {
            "gov.contrib.ssa.owners_draw.in_effect": {"2027-01-01.2027-12-31": True},
            "gov.contrib.ssa.owners_draw.half_seca_deduction": {
                "2027-01-01.2027-12-31": True
            },
            "gov.contrib.ssa.owners_draw.start_year": {"2027-01-01.2027-12-31": 2027},
            "gov.contrib.ssa.owners_draw.phase_in_years": {"2027-01-01.2027-12-31": 1},
            "gov.contrib.ssa.owners_draw.material_participation_only": {
                "2027-01-01.2027-12-31": False
            },
        },
        country_id="us",
    )
    assert qbid(
        {
            "people": {
                "a": {
                    "age": {2027: 40},
                    "employment_income": {2027: 50_000},
                    "self_employment_income": {2027: 1_080},
                    "partnership_income": {2027: -1_000},
                    "partnership_self_employment_net_earnings": {2027: -1_000},
                    "s_corp_income": {2027: 1_500},
                    "passive_partnership_s_corp_income": {2027: 500},
                    "owners_draw_subsets_are_disjoint": {2027: True},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        },
        year=2027,
        reform=reform_od_non_mp,
    )[0] == pytest.approx(298.82, abs=0.5)

    # P1 #11: Tuple-based Python axis preserves explicit zero overlap
    r_tuple = qbid(
        {
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 1_000},
                    "partnership_self_employment_net_earnings": {2026: 1_000},
                    "passive_partnership_s_corp_income": {2026: 1_000},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
            "axes": [
                (
                    {
                        "name": "eitc_passive_income_also_in_earned_income",
                        "min": 0,
                        "max": 1_000,
                        "count": 2,
                        "period": "2026",
                        "index": 0,
                    },
                )
            ],
        }
    )
    assert r_tuple[0] == pytest.approx(385.87, abs=0.1)
    assert r_tuple[1] == pytest.approx(400.0, abs=0.01)

    # P1 #12: Reversed-key reload of to_input_dict() preserves per-person explicit marker
    sim12 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 1_000},
                    "partnership_self_employment_net_earnings": {2026: 1_000},
                    "passive_partnership_s_corp_income": {2026: 1_000},
                },
                "b": {
                    "age": {2026: 40},
                    "eitc_passive_income_also_in_earned_income": {2026: 0},
                },
            },
            "tax_units": {"ta": {"members": ["a"]}, "tb": {"members": ["b"]}},
            "households": {"ha": {"members": ["a"]}, "hb": {"members": ["b"]}},
        }
    )
    exported = sim12.to_input_dict()
    rev_exported = dict(reversed(list(exported.items())))
    sim12_re = SimulationBuilder().build_from_dict(
        sim12.tax_benefit_system, rev_exported
    )
    re12 = sim12_re.calculate("qualified_business_income_deduction", 2026)
    assert re12[0] == pytest.approx(400.0, abs=0.01)
    assert re12[1] == pytest.approx(0.0, abs=0.01)
