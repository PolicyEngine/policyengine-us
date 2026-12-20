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


def test_r4_all_14_edge_cases():
    from policyengine_core.data import Dataset
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.model_api import Variable, Person, YEAR, USD

    # P1 #1: Mixed SE income cent normalization hits exact $1,000 threshold -> $400
    sim1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "self_employment_income": {2026: 1_076.02},
                    "partnership_income": {2026: 538.01},
                    "partnership_self_employment_net_earnings": {2026: 538.01},
                    "passive_partnership_s_corp_income": {2026: 538.01},
                    "self_employment_tax_ald_person": {2026: 114.03},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    assert sim1.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #2: Passive farm_rent_income and rental_income do not trigger $400 active floor
    for passive_var in ("farm_rent_income", "rental_income"):
        sim2 = Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {2026: 40},
                        "employment_income": {2026: 50_000},
                        "s_corp_income": {2026: 900},
                        "partnership_income": {2026: -100},
                        "passive_partnership_s_corp_income": {2026: -100},
                        passive_var: {2026: 100},
                    }
                },
                "tax_units": {"t": {"members": ["a"]}},
                "households": {"h": {"members": ["a"]}},
            }
        )
        assert sim2.calculate("qualified_business_income_deduction", 2026)[
            0
        ] == pytest.approx(180.0, abs=0.01)

    # P1 #3: Negative partnership SE overlap keeps passive owners' draw passive
    od_reform = Reform.from_dict(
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
    sim3 = Simulation(
        reform=od_reform,
        situation={
            "people": {
                "a": {
                    "age": {2027: 40},
                    "employment_income": {2027: 50_000},
                    "self_employment_income": {2027: 1_085},
                    "partnership_income": {2027: -500},
                    "partnership_self_employment_net_earnings": {2027: -500},
                    "s_corp_income": {2027: 500},
                    "passive_partnership_s_corp_income": {2027: 0},
                    "eitc_passive_income_also_in_earned_income": {2027: -500},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        },
    )
    assert sim3.calculate("qualified_business_income_deduction", 2027)[
        0
    ] == pytest.approx(415.0, abs=0.5)

    # P1 #4: Signed negative passive partnership SE preserves passive S-corp SEHI
    sim4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "self_employment_income": {2026: 1_100},
                    "partnership_income": {2026: -500},
                    "partnership_self_employment_net_earnings": {2026: -500},
                    "eitc_passive_income_also_in_earned_income": {2026: -500},
                    "s_corp_income": {2026: 500},
                    "passive_partnership_s_corp_income": {2026: 0},
                    "s_corp_shareholder_medicare_wages": {2026: 1_500},
                    "self_employed_health_insurance_premiums": {2026: 100},
                    "self_employed_health_insurance_plan_business": {
                        2026: "S_CORPORATION"
                    },
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    assert sim4.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #5: Active partnership does not block recognizing passive S-corp loss for SEHI
    sim5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "partnership_income": {2026: 1_100},
                    "partnership_self_employment_net_earnings": {2026: 1_100},
                    "eitc_passive_income_also_in_earned_income": {2026: 0},
                    "s_corp_income": {2026: -500},
                    "passive_partnership_s_corp_income": {2026: -500},
                    "rental_income": {2026: 500},
                    "rental_income_would_be_qualified": {2026: False},
                    "s_corp_shareholder_medicare_wages": {2026: 1_500},
                    "self_employed_health_insurance_premiums": {2026: 100},
                    "self_employed_health_insurance_plan_business": {
                        2026: "S_CORPORATION"
                    },
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    assert sim5.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #6: Direct combined partnership_s_corp_income preserves passive S-corp SEHI
    sim6 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "self_employment_income": {2026: 1_100},
                    "partnership_s_corp_income": {2026: 500},
                    "passive_partnership_s_corp_income": {2026: 500},
                    "s_corp_shareholder_medicare_wages": {2026: 1_500},
                    "self_employed_health_insurance_premiums": {2026: 100},
                    "self_employed_health_insurance_plan_business": {
                        2026: "S_CORPORATION"
                    },
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    assert sim6.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #7: Direct QBI override with passive SE-tax deduction -> $400
    sim7 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "qualified_business_income": {2026: 1_464.68},
                    "partnership_self_employment_net_earnings": {2026: 500},
                    "passive_partnership_s_corp_income": {2026: 500},
                    "self_employment_tax_ald_person": {2026: 35.32},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        }
    )
    assert sim7.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #8: Structural reform replacing qualified_business_income formula -> $0
    class zero_qbi(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD

        def formula(person, period, parameters):
            return np.zeros(person.count, dtype=np.float32)

    class ZeroQBIReform(Reform):
        def apply(self):
            self.update_variable(zero_qbi)

    zero_qbi.__name__ = "qualified_business_income"
    sim8 = Simulation(
        reform=ZeroQBIReform,
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "s_corp_income": {2026: 1_000},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        },
    )
    assert sim8.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)

    # P1 #9: Income-definition reform excluding Schedule C does not charge Schedule C SE tax
    inc_def_reform = Reform.from_dict(
        {
            "gov.irs.deductions.qbi.income_definition": {
                "2026-01-01.2100-12-31": ["partnership_s_corp_income"]
            }
        },
        country_id="us",
    )
    sim9 = Simulation(
        reform=inc_def_reform,
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 500},
                    "passive_partnership_s_corp_income": {2026: 500},
                    "self_employment_income": {2026: 1_000},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        },
    )
    assert sim9.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #10: Empty income_definition does not crash and preserves SSTB $400 floor
    empty_def_reform = Reform.from_dict(
        {"gov.irs.deductions.qbi.income_definition": {"2026-01-01.2100-12-31": []}},
        country_id="us",
    )
    sim10 = Simulation(
        reform=empty_def_reform,
        situation={
            "people": {
                "a": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "sstb_self_employment_income": {2026: 1_100},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"]}},
        },
    )
    assert sim10.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #11, #12, #13: extract_person, build_from_variables, DataFrame reversed columns, multi-year 2027 overlap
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
    # P1 #11: extract_person(0) preserves false marker -> $400
    sim11_re = Simulation(situation=sim12.extract_person(0))
    assert sim11_re.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    # P1 #12: build_from_variables reversed order preserves [400, 0]
    exported = sim12.to_input_dict()
    rev_exported = dict(reversed(list(exported.items())))
    var_only = {
        k: v for k, v in rev_exported.items() if k in sim12.tax_benefit_system.variables
    }
    sim12_vars = SimulationBuilder().build_from_variables(
        sim12.tax_benefit_system, var_only
    )
    r_vars = sim12_vars.calculate("qualified_business_income_deduction", 2026)
    assert r_vars[0] == pytest.approx(400.0, abs=0.01)
    assert r_vars[1] == pytest.approx(0.0, abs=0.01)

    # P1 #12b: Dataset flat DataFrame with reversed columns preserves [400, 0]
    from policyengine_us import Microsimulation

    df = sim12.to_input_dataframe()
    for ent in (
        "person",
        "tax_unit",
        "household",
        "family",
        "spm_unit",
        "marital_unit",
    ):
        df[f"{ent}_id"] = [0, 1]
    rev_df = df[list(reversed(df.columns))]
    ds = Dataset.from_dataframe(rev_df, time_period=2026)
    sim12_ds = Microsimulation(dataset=ds)
    r_ds = sim12_ds.calculate("qualified_business_income_deduction", 2026).values
    assert r_ds[0] == pytest.approx(400.0, abs=0.01)
    assert r_ds[1] == pytest.approx(0.0, abs=0.01)

    # P1 #13: Saved 2026 marker does not suppress explicit 2027 overlap [0, 0]
    exp_2027 = {k: (dict(v) if isinstance(v, dict) else v) for k, v in exported.items()}
    exp_2027["eitc_passive_income_also_in_earned_income"][2027] = np.array(
        [0.0, 0.0], dtype=np.float32
    )
    sim13 = SimulationBuilder().build_from_dict(sim12.tax_benefit_system, exp_2027)
    assert sim13.calculate("qualified_business_income_deduction", 2027)[
        0
    ] == pytest.approx(404.74, abs=0.5)

    # P1 #14: np.int64(0) axis index marks explicit zero overlap
    sit14 = sim12.tax_benefit_system.preprocess_situation(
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
                        "index": np.int64(0),
                    },
                )
            ],
        }
    )
    sim14 = SimulationBuilder().build_from_entities(sim12.tax_benefit_system, sit14)
    r14 = sim14.calculate("qualified_business_income_deduction", 2026)
    assert r14[0] == pytest.approx(385.87, abs=0.1)
    assert r14[1] == pytest.approx(400.0, abs=0.01)
