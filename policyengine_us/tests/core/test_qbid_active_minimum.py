"""Regression tests for section 199A(i) active QBI minimum reforms and branches."""

from functools import lru_cache

import numpy as np
import pytest

from policyengine_core.data import Dataset
from policyengine_core.reforms import Reform
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_us import Microsimulation, Simulation
from policyengine_us.model_api import USD, YEAR, Person, Variable
from policyengine_us.reforms.ssa.owners_draw import create_owners_draw
from policyengine_us.system import system as default_us_system


def _one_person(person_inputs, *, year=2026, state_code="TX"):
    return {
        "people": {"a": {"age": {year: 40}, **person_inputs}},
        "tax_units": {"t": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {year: state_code}}},
    }


def _two_person_overlap_situation():
    return {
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


def _calc_qbid(situation, *, year=2026, tbs=None):
    target_tbs = default_us_system if tbs is None else tbs
    preprocessed = target_tbs.preprocess_situation(situation)
    sim = SimulationBuilder().build_from_entities(target_tbs, preprocessed)
    return sim.calculate("qualified_business_income_deduction", year)


@lru_cache(maxsize=None)
def _owners_draw_system(material_participation_only: bool):
    params = {
        "gov.contrib.ssa.owners_draw.in_effect": {"2027-01-01.2100-12-31": True},
        "gov.contrib.ssa.owners_draw.start_year": {"2027-01-01.2100-12-31": 2027},
        "gov.contrib.ssa.owners_draw.phase_in_years": {"2027-01-01.2100-12-31": 1},
        "gov.contrib.ssa.owners_draw.half_seca_deduction": {
            "2027-01-01.2100-12-31": True
        },
    }
    if not material_participation_only:
        params["gov.contrib.ssa.owners_draw.material_participation_only"] = {
            "2027-01-01.2100-12-31": False
        }
    od_params = Reform.from_dict(params, country_id="us")
    return default_us_system.derive_reform_system((create_owners_draw(), od_params))


@lru_cache(maxsize=None)
def _param_reform_system(key: str, period_key: str, value):
    actual = list(value) if isinstance(value, tuple) else value
    reform = Reform.from_dict({key: {period_key: actual}}, country_id="us")
    return default_us_system.derive_reform_system(reform)


@lru_cache(maxsize=None)
def _zero_variable_system(variable_name: str):
    class zero_var(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        unit = USD

        def formula(person, period, parameters):
            return np.zeros(person.count, dtype=np.float32)

    zero_var.__name__ = variable_name

    class ZeroVarReform(Reform):
        def apply(self):
            self.update_variable(zero_var)

    return default_us_system.derive_reform_system(ZeroVarReform)


def test_qbi_abolition_reform_blocks_active_minimum_reconstruction():
    tbs = _param_reform_system(
        "gov.abolitions.qualified_business_income", "2026-01-01.2100-12-31", True
    )
    sit = _one_person(
        {
            "employment_income": {2026: 60_000},
            "s_corp_income": {2026: 1_000},
            "partnership_income": {2026: 100},
            "passive_partnership_s_corp_income": {2026: 100},
        }
    )
    sim = SimulationBuilder().build_from_entities(tbs, tbs.preprocess_situation(sit))
    assert sim.calculate("qualified_business_income", 2026)[0] == pytest.approx(0.0)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0)


def test_pass_through_abolition_does_not_create_fictitious_active_qbi():
    tbs = _param_reform_system(
        "gov.abolitions.partnership_s_corp_income", "2026-01-01.2100-12-31", True
    )
    sit = _one_person(
        {
            "employment_income": {2026: 60_000},
            "partnership_income": {2026: -1_000},
            "passive_partnership_s_corp_income": {2026: -1_000},
            "rental_income": {2026: 1_000},
            "rental_income_would_be_qualified": {2026: False},
        }
    )
    assert _calc_qbid(sit, tbs=tbs)[0] == pytest.approx(0.0)


def test_supplying_unchanged_calculated_qbi_preserves_mixed_sstb_minimum():
    base = _one_person(
        {
            "employment_income": {2026: 300_000},
            "self_employment_income": {2026: 1_050},
            "sstb_self_employment_income": {2026: 1_000},
            "partnership_income": {2026: 900},
            "passive_partnership_s_corp_income": {2026: 900},
        }
    )
    sim = Simulation(situation=base)
    calc_qbi = float(sim.calculate("qualified_business_income", 2026)[0])
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    supplied = {
        "people": {
            "a": {
                **base["people"]["a"],
                "qualified_business_income": {2026: calc_qbi},
            }
        },
        "tax_units": base["tax_units"],
        "households": base["households"],
    }
    assert _calc_qbid(supplied)[0] == pytest.approx(400.0, abs=0.01)


def test_owners_draw_reform_allocates_active_se_tax_to_draw_profits():
    tbs = _owners_draw_system(material_participation_only=True)
    sit = _one_person(
        {
            "employment_income": {2027: 60_000},
            "s_corp_income": {2027: 1_030},
            "partnership_income": {2027: 500},
            "partnership_self_employment_net_earnings": {2027: 500},
            "passive_partnership_s_corp_income": {2027: 500},
            "eitc_passive_income_also_in_earned_income": {2027: 500},
            "owners_draw_passive_se_overlap": {2027: 500},
        },
        year=2027,
    )
    assert _calc_qbid(sit, year=2027, tbs=tbs)[0] == pytest.approx(287.14, abs=0.05)


@pytest.mark.parametrize(
    "extra_inputs",
    [
        {"owners_draw_subsets_are_disjoint": {2027: True}},
        {"owners_draw_passive_se_overlap": {2027: 0}},
    ],
)
def test_owners_draw_honors_disjoint_and_zero_overlap(extra_inputs):
    tbs = _owners_draw_system(material_participation_only=True)
    sit = _one_person(
        {
            "employment_income": {2027: 60_000},
            "partnership_income": {2027: 1_080},
            "partnership_self_employment_net_earnings": {2027: 1_080},
            "s_corp_income": {2027: 500},
            "passive_partnership_s_corp_income": {2027: 500},
            **extra_inputs,
        },
        year=2027,
    )
    assert _calc_qbid(sit, year=2027, tbs=tbs)[0] == pytest.approx(300.74, abs=0.05)


def test_owners_draw_passive_draw_tax_excluded_when_material_participation_off():
    tbs = _owners_draw_system(material_participation_only=False)
    sit = _one_person(
        {
            "employment_income": {2027: 60_000},
            "self_employment_income": {2027: 1_110},
            "s_corp_income": {2027: 500},
            "passive_partnership_s_corp_income": {2027: 500},
        },
        year=2027,
    )
    assert _calc_qbid(sit, year=2027, tbs=tbs)[0] == pytest.approx(415.0, abs=0.5)


def test_owners_draw_explicit_overlap_on_net_zero_passive():
    tbs_mp = _owners_draw_system(material_participation_only=True)
    sit_net_zero = _one_person(
        {
            "self_employment_income": {2027: 1_110},
            "partnership_income": {2027: 500},
            "partnership_self_employment_net_earnings": {2027: 500},
            "s_corp_income": {2027: -500},
            "passive_partnership_s_corp_income": {2027: 0},
            "owners_draw_passive_se_overlap": {2027: 500},
        },
        year=2027,
    )
    assert _calc_qbid(sit_net_zero, year=2027, tbs=tbs_mp)[0] == pytest.approx(
        415.0, abs=1.0
    )


def test_owners_draw_disjoint_signed_partnership_loss():
    tbs_non_mp = _owners_draw_system(material_participation_only=False)
    sit_loss = _one_person(
        {
            "employment_income": {2027: 50_000},
            "self_employment_income": {2027: 1_080},
            "partnership_income": {2027: -1_000},
            "partnership_self_employment_net_earnings": {2027: -1_000},
            "s_corp_income": {2027: 1_500},
            "passive_partnership_s_corp_income": {2027: 500},
            "owners_draw_subsets_are_disjoint": {2027: True},
        },
        year=2027,
    )
    assert _calc_qbid(sit_loss, year=2027, tbs=tbs_non_mp)[0] == pytest.approx(
        298.82, abs=0.5
    )


def test_owners_draw_explicit_negative_overlap_on_net_zero_passive():
    tbs_non_mp = _owners_draw_system(material_participation_only=False)
    sit_neg_overlap = _one_person(
        {
            "employment_income": {2027: 50_000},
            "self_employment_income": {2027: 1_085},
            "partnership_income": {2027: -500},
            "partnership_self_employment_net_earnings": {2027: -500},
            "s_corp_income": {2027: 500},
            "passive_partnership_s_corp_income": {2027: 0},
            "eitc_passive_income_also_in_earned_income": {2027: -500},
        },
        year=2027,
    )
    assert _calc_qbid(sit_neg_overlap, year=2027, tbs=tbs_non_mp)[0] == pytest.approx(
        415.0, abs=0.5
    )


def test_dependent_only_overlap_axis_does_not_alter_filer_deduction():
    sit = {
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
        "households": {"h1": {"members": ["filer", "dep"], "state_code": {2026: "TX"}}},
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
    np.testing.assert_allclose(_calc_qbid(sit), [400.0, 400.0], atol=0.01)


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
    sim1 = Simulation(situation=situation)
    branch1 = sim1.get_branch("explicit_zero_overlap")
    branch1.set_input("eitc_passive_income_also_in_earned_income", 2026, [0, 0])
    assert branch1.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(385.87, abs=0.01)
    assert sim1.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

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


@pytest.mark.parametrize(
    "case_name,situation",
    [
        (
            "fully_passive_partnership_se_cents",
            _one_person(
                {
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 500.01},
                    "partnership_self_employment_net_earnings": {2026: 500.01},
                    "passive_partnership_s_corp_income": {2026: 500.01},
                }
            ),
        ),
        (
            "mixed_se_income_cent_threshold",
            _one_person(
                {
                    "employment_income": {2026: 50_000},
                    "self_employment_income": {2026: 1_076.02},
                    "partnership_income": {2026: 538.01},
                    "partnership_self_employment_net_earnings": {2026: 538.01},
                    "passive_partnership_s_corp_income": {2026: 538.01},
                    "self_employment_tax_ald_person": {2026: 114.03},
                }
            ),
        ),
        (
            "joint_multi_component_spouse_no_passive",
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
            },
        ),
    ],
)
def test_cent_exact_threshold_case(case_name, situation):
    assert _calc_qbid(situation)[0] == pytest.approx(400.0, abs=0.01)


def test_mixed_schedule_c_sstb_and_farm_exact_cent_threshold():
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "self_employment_income": {2026: 500.0},
            "sstb_self_employment_income": {2026: 475.92},
            "farm_operations_income": {2026: 100.10},
            "partnership_income": {2026: 538.01},
            "partnership_self_employment_net_earnings": {2026: 538.01},
            "passive_partnership_s_corp_income": {2026: 538.01},
            "self_employment_tax_ald_person": {2026: 114.03},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_joint_sstb_phaseout_exact_fractional_cents_minimum():
    sit = {
        "people": {
            "a": {
                "age": {2026: 40},
                "employment_income": {2026: 560_700},
                "s_corp_income": {2026: 1_000.01},
                "business_is_sstb": {2026: True},
            },
            "b": {
                "age": {2026: 40},
                "s_corp_income": {2026: 8_999.99},
                "business_is_sstb": {2026: True},
            },
        },
        "tax_units": {"t": {"members": ["a", "b"], "taxable_income": {2026: 538_500}}},
        "households": {"h": {"members": ["a", "b"], "state_code": {2026: "TX"}}},
    }
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


@pytest.mark.parametrize(
    "case_name,situation",
    [
        (
            "spouse_se_tax_isolation",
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
            },
        ),
        (
            "nonqualified_schedule_c_excluded",
            _one_person(
                {
                    "employment_income": {2026: 60_000},
                    "s_corp_income": {2026: 1_000},
                    "partnership_income": {2026: 500},
                    "passive_partnership_s_corp_income": {2026: 500},
                    "self_employment_income": {2026: 1_000},
                    "self_employment_income_would_be_qualified": {2026: False},
                }
            ),
        ),
    ],
)
def test_se_tax_isolation_case(case_name, situation):
    assert _calc_qbid(situation)[0] == pytest.approx(400.0, abs=0.01)


@pytest.mark.parametrize("passive_var", ["farm_rent_income", "rental_income"])
def test_passive_rental_sources_do_not_trigger_active_floor(passive_var):
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "s_corp_income": {2026: 900},
            "partnership_income": {2026: -100},
            "passive_partnership_s_corp_income": {2026: -100},
            passive_var: {2026: 100},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(180.0, abs=0.01)


@pytest.mark.parametrize("plan", ["S_CORPORATION", "UNSPECIFIED"])
def test_active_partnership_se_does_not_dilute_passive_scorp_sehi(plan):
    sit = _one_person(
        {
            "partnership_income": {2026: 1_100},
            "partnership_self_employment_net_earnings": {2026: 1_100},
            "eitc_passive_income_also_in_earned_income": {2026: 0},
            "s_corp_income": {2026: 500},
            "passive_partnership_s_corp_income": {2026: 500},
            "s_corp_shareholder_medicare_wages": {2026: 1_500},
            "self_employed_health_insurance_ald_person": {2026: 100},
            "self_employed_health_insurance_plan_business": {2026: plan},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


@pytest.mark.parametrize(
    "case_name,person_inputs",
    [
        (
            "signed_negative_passive_partnership_se",
            {
                "employment_income": {2026: 50_000},
                "self_employment_income": {2026: 1_100},
                "partnership_income": {2026: -500},
                "partnership_self_employment_net_earnings": {2026: -500},
                "eitc_passive_income_also_in_earned_income": {2026: -500},
                "s_corp_income": {2026: 500},
                "passive_partnership_s_corp_income": {2026: 0},
                "s_corp_shareholder_medicare_wages": {2026: 1_500},
                "self_employed_health_insurance_premiums": {2026: 100},
                "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
            },
        ),
        (
            "active_partnership_with_passive_scorp_loss",
            {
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
                "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
            },
        ),
        (
            "direct_combined_positive_passthrough",
            {
                "employment_income": {2026: 50_000},
                "self_employment_income": {2026: 1_100},
                "partnership_s_corp_income": {2026: 500},
                "passive_partnership_s_corp_income": {2026: 500},
                "s_corp_shareholder_medicare_wages": {2026: 1_500},
                "self_employed_health_insurance_premiums": {2026: 100},
                "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
            },
        ),
    ],
)
def test_passive_scorp_sehi_attribution_case(case_name, person_inputs):
    assert _calc_qbid(_one_person(person_inputs))[0] == pytest.approx(400.0, abs=0.01)


def test_direct_combined_zero_passthrough_preserves_passive_scorp_sehi():
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "self_employment_income": {2026: 1_100},
            "partnership_s_corp_income": {2026: 0},
            "partnership_self_employment_net_earnings": {2026: -500},
            "eitc_passive_income_also_in_earned_income": {2026: -500},
            "passive_partnership_s_corp_income": {2026: 0},
            "s_corp_shareholder_medicare_wages": {2026: 1_500},
            "self_employed_health_insurance_premiums": {2026: 100},
            "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_direct_qbi_override_restores_passive_se_tax_with_positive_sstb():
    sit = _one_person(
        {
            "employment_income": {2026: 300_000},
            "qualified_business_income": {2026: 1_493.31},
            "partnership_self_employment_net_earnings": {2026: 500},
            "passive_partnership_s_corp_income": {2026: 500},
            "sstb_self_employment_income": {2026: 500},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_structural_zero_qbi_reform_with_active_scorp():
    tbs = _zero_variable_system("qualified_business_income")
    assert _calc_qbid(
        _one_person(
            {"employment_income": {2026: 50_000}, "s_corp_income": {2026: 1_000}}
        ),
        tbs=tbs,
    )[0] == pytest.approx(0.0, abs=0.01)


def test_structural_zero_qbi_reform_with_passive_loss():
    tbs = _zero_variable_system("qualified_business_income")
    assert _calc_qbid(
        _one_person(
            {
                "employment_income": {2026: 50_000},
                "partnership_income": {2026: -1_000},
                "passive_partnership_s_corp_income": {2026: -1_000},
                "rental_income": {2026: 1_000},
                "rental_income_would_be_qualified": {2026: False},
            }
        ),
        tbs=tbs,
    )[0] == pytest.approx(0.0, abs=0.01)


def test_structural_zero_sstb_reform_does_not_create_active_loss():
    tbs = _zero_variable_system("sstb_qualified_business_income")
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "s_corp_income": {2026: 1_000},
            "sstb_self_employment_income": {2026: 1_000},
            "partnership_income": {2026: 500},
            "passive_partnership_s_corp_income": {2026: 500},
        }
    )
    assert _calc_qbid(sit, tbs=tbs)[0] == pytest.approx(400.0, abs=0.01)


def test_income_definition_reform_excludes_schedule_c():
    tbs_pt_only = _param_reform_system(
        "gov.irs.deductions.qbi.income_definition",
        "2026-01-01.2100-12-31",
        ("partnership_s_corp_income",),
    )
    assert _calc_qbid(
        _one_person(
            {
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 1_000},
                "partnership_income": {2026: 500},
                "passive_partnership_s_corp_income": {2026: 500},
                "self_employment_income": {2026: 1_000},
            }
        ),
        tbs=tbs_pt_only,
    )[0] == pytest.approx(400.0, abs=0.01)


def test_income_definition_reform_handles_empty_list():
    tbs_empty = _param_reform_system(
        "gov.irs.deductions.qbi.income_definition",
        "2026-01-01.2100-12-31",
        (),
    )
    assert _calc_qbid(
        _one_person(
            {
                "employment_income": {2026: 50_000},
                "sstb_self_employment_income": {2026: 1_100},
            }
        ),
        tbs=tbs_empty,
    )[0] == pytest.approx(400.0, abs=0.01)


@pytest.mark.parametrize("axis_index", [0, np.int64(0)])
def test_tuple_axes_with_int_and_numpy_index_preserve_explicit_zero(axis_index):
    sit = {
        **_one_person(
            {
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 1_000},
                "partnership_income": {2026: 1_000},
                "partnership_self_employment_net_earnings": {2026: 1_000},
                "passive_partnership_s_corp_income": {2026: 1_000},
            }
        ),
        "axes": [
            (
                {
                    "name": "eitc_passive_income_also_in_earned_income",
                    "min": 0,
                    "max": 1_000,
                    "count": 2,
                    "period": "2026",
                    "index": axis_index,
                },
            )
        ],
    }
    res = _calc_qbid(sit)
    assert res[0] == pytest.approx(385.87, abs=0.1)
    assert res[1] == pytest.approx(400.0, abs=0.01)


def test_axis_with_none_period_preserves_other_year_overlap_marker():
    sit = {
        "people": {
            "a": {
                "age": {2026: 40, 2027: 41},
                "employment_income": {2026: 50_000, 2027: 50_000},
                "s_corp_income": {2026: 1_000, 2027: 1_000},
                "partnership_income": {2026: 1_000, 2027: 1_000},
                "partnership_self_employment_net_earnings": {2026: 1_000, 2027: 1_000},
                "passive_partnership_s_corp_income": {2026: 1_000, 2027: 1_000},
                "eitc_passive_income_also_in_earned_income": {2026: 0},
            }
        },
        "tax_units": {"t": {"members": ["a"]}},
        "households": {"h": {"members": ["a"]}},
        "axes": [
            [
                {
                    "name": "eitc_passive_income_also_in_earned_income",
                    "min": 0,
                    "max": 1_000,
                    "count": 2,
                    "period": None,
                }
            ]
        ],
    }
    sb = SimulationBuilder()
    sb.set_default_period(2027)
    sim = sb.build_from_entities(
        default_us_system,
        default_us_system.preprocess_situation(sit, default_period=2027),
    )
    np.testing.assert_allclose(
        sim.calculate("qualified_business_income_deduction", 2026),
        [385.87, 385.87],
        atol=0.1,
    )


@pytest.mark.parametrize(
    ("marker_key", "overlap_key"),
    [(2026, "2026"), ("2026", 2026), ("2026-01", "2026"), ("2026-01-01", 2026)],
)
def test_string_int_and_short_period_keys_preserve_false_overlap_marker(
    marker_key, overlap_key
):
    sim12 = Simulation(situation=_two_person_overlap_situation())
    tbs = sim12.tax_benefit_system
    ext = sim12.extract_person(0)
    pid = next(iter(ext["people"]))
    ext["people"][pid]["eitc_passive_income_also_in_earned_income_is_explicit"] = {
        marker_key: False
    }
    ext["people"][pid]["eitc_passive_income_also_in_earned_income"] = {overlap_key: 0.0}
    assert _calc_qbid(ext)[0] == pytest.approx(400.0, abs=0.01)

    exported = sim12.to_input_dict()
    exp_short = {
        k: (dict(v) if isinstance(v, dict) else v) for k, v in exported.items()
    }
    orig_marker = exp_short[
        "eitc_passive_income_also_in_earned_income_is_explicit"
    ].pop("2026")
    exp_short["eitc_passive_income_also_in_earned_income_is_explicit"][marker_key] = (
        orig_marker
    )
    sim_flat = SimulationBuilder().build_from_dict(tbs, exp_short)
    assert sim_flat.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_build_from_dict_preserves_overlap_marker_regardless_of_order():
    sim12 = Simulation(situation=_two_person_overlap_situation())
    tbs = sim12.tax_benefit_system
    rev_exported = dict(reversed(list(sim12.to_input_dict().items())))
    sim_dict = SimulationBuilder().build_from_dict(tbs, rev_exported)
    np.testing.assert_allclose(
        sim_dict.calculate("qualified_business_income_deduction", 2026),
        [400.0, 0.0],
        atol=0.01,
    )


def test_build_from_variables_preserves_overlap_marker_regardless_of_order():
    sim12 = Simulation(situation=_two_person_overlap_situation())
    tbs = sim12.tax_benefit_system
    rev_exported = dict(reversed(list(sim12.to_input_dict().items())))
    var_only = {k: v for k, v in rev_exported.items() if k in tbs.variables}
    sim_vars = SimulationBuilder().build_from_variables(tbs, var_only)
    np.testing.assert_allclose(
        sim_vars.calculate("qualified_business_income_deduction", 2026),
        [400.0, 0.0],
        atol=0.01,
    )


def test_dataset_dataframe_preserves_overlap_marker_regardless_of_order():
    sim12 = Simulation(situation=_two_person_overlap_situation())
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
    ds = Dataset.from_dataframe(df[list(reversed(df.columns))], time_period=2026)
    sim_ds = Microsimulation(dataset=ds)
    np.testing.assert_allclose(
        np.asarray(sim_ds.calculate("qualified_business_income_deduction", 2026)),
        [400.0, 0.0],
        atol=0.01,
    )


def test_saved_overlap_marker_distinguishes_later_and_noncalendar_annual_periods():
    sim12 = Simulation(situation=_two_person_overlap_situation())
    tbs = sim12.tax_benefit_system
    exported = sim12.to_input_dict()

    exp_2027 = {k: (dict(v) if isinstance(v, dict) else v) for k, v in exported.items()}
    exp_2027["eitc_passive_income_also_in_earned_income"][2027] = np.array(
        [0.0, 0.0], dtype=np.float32
    )
    sim_2027 = SimulationBuilder().build_from_dict(tbs, exp_2027)
    assert sim_2027.calculate("qualified_business_income_deduction", 2027)[
        0
    ] == pytest.approx(404.74, abs=0.5)

    exp_mid = {k: (dict(v) if isinstance(v, dict) else v) for k, v in exported.items()}
    exp_mid["eitc_passive_income_also_in_earned_income"]["year:2026-07"] = np.array(
        [0.0, 0.0], dtype=np.float32
    )
    sim_mid = SimulationBuilder().build_from_dict(tbs, exp_mid)
    assert sim_mid.calculate("qualified_business_income_deduction", "year:2026-07")[
        0
    ] == pytest.approx(385.87, abs=0.1)


def test_zero_qbi_reform_isolated_across_filers_and_extract_person():
    from policyengine_core.reforms import Reform

    class ZeroQBIReform(Reform):
        def apply(self):
            class qualified_business_income(Variable):
                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=np.float32)

            self.update_variable(qualified_business_income)

    sit_zero_qbi = {
        "people": {
            "a": {
                "employment_income": {2026: 50_000},
                "partnership_income": {2026: -1_000},
                "s_corp_income": {2026: 1_000},
                "passive_partnership_s_corp_income": {2026: -1_000},
            },
            "b": {"qualified_business_income": {2026: 0}},
        },
        "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
    }
    sim_zq = Simulation(situation=sit_zero_qbi, reform=ZeroQBIReform)
    assert sim_zq.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)
    sim_zq_ex = Simulation(situation=sim_zq.extract_person(0), reform=ZeroQBIReform)
    assert sim_zq_ex.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)


def test_zero_sstb_reform_isolated_across_filers_and_extract_person():
    from policyengine_core.reforms import Reform

    class ZeroSSTBReform(Reform):
        def apply(self):
            class sstb_qualified_business_income(Variable):
                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=np.float32)

            self.update_variable(sstb_qualified_business_income)

    sit_zero_sstb = {
        "people": {
            "a": {
                "employment_income": {2026: 50_000},
                "self_employment_income": {2026: 1_100},
                "sstb_self_employment_income": {2026: -500},
            },
            "b": {"sstb_qualified_business_income": {2026: 0}},
        },
        "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
    }
    sim_zs = Simulation(situation=sit_zero_sstb, reform=ZeroSSTBReform)
    expected_zs = float(
        sim_zs.calculate("qualified_business_income_deduction", 2026)[0]
    )
    assert expected_zs == pytest.approx(400.0, abs=0.01)
    sim_zs_ex = Simulation(situation=sim_zs.extract_person(0), reform=ZeroSSTBReform)
    assert sim_zs_ex.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(expected_zs, abs=0.01)


def _make_wrapper_qbi_reform():
    from policyengine_core.reforms import Reform
    from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
        qualified_business_income as orig_qbi_var,
    )

    class WrapperQBIReform(Reform):
        def apply(self):
            orig_fn = orig_qbi_var.formula

            class qualified_business_income(Variable):
                def formula(person, period, parameters):
                    return orig_fn(person, period, parameters)

            self.update_variable(qualified_business_income)

    return WrapperQBIReform


def _make_half_qbi_reform():
    from policyengine_core.reforms import Reform
    from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
        qualified_business_income as orig_qbi_var,
    )

    class HalfQBIReform(Reform):
        def apply(self):
            orig_fn = orig_qbi_var.formula

            class qualified_business_income(Variable):
                def formula(person, period, parameters):
                    return 0.5 * orig_fn(person, period, parameters)

            self.update_variable(qualified_business_income)

    return HalfQBIReform


def test_wrapper_qbi_reform_excludes_passive():
    sim_wrap = Simulation(
        situation=_one_person(
            {
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 1_000},
                "passive_partnership_s_corp_income": {2026: 1_000},
            }
        ),
        reform=_make_wrapper_qbi_reform(),
    )
    assert sim_wrap.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(200.0, abs=0.01)


def test_half_qbi_reform_excludes_passive():
    sim_half = Simulation(
        situation=_one_person(
            {
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 2_000},
                "passive_partnership_s_corp_income": {2026: 2_000},
            }
        ),
        reform=_make_half_qbi_reform(),
    )
    assert sim_half.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(200.0, abs=0.01)


def test_zero_pass_through_reform_creates_no_fictitious_active_qbi():
    from policyengine_core.reforms import Reform

    class ZeroPassThroughReform(Reform):
        def apply(self):
            class partnership_s_corp_income(Variable):
                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=np.float32)

            self.update_variable(partnership_s_corp_income)

    sim_zero_pt = Simulation(
        situation=_one_person(
            {
                "employment_income": {2026: 50_000},
                "partnership_income": {2026: -1_000},
                "passive_partnership_s_corp_income": {2026: -1_000},
            }
        ),
        reform=ZeroPassThroughReform,
    )
    assert sim_zero_pt.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)


def test_compound_overlap_write_preserves_preexisting_year_and_marks_new_year():
    sim_2yr = Simulation(situation=_two_person_overlap_situation())
    sim_2yr.set_input(
        "eitc_passive_income_also_in_earned_income", "month:2026-01:24", [0.0, 0.0]
    )
    assert sim_2yr.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)
    assert sim_2yr.calculate("qualified_business_income_deduction", 2027)[
        0
    ] == pytest.approx(404.74, abs=0.5)


def test_compound_branch_overlap_write_marks_newly_supplied_branch_years():
    sim = Simulation(situation=_two_person_overlap_situation())
    br = sim.get_branch("compound_overlap_branch")
    br.set_input(
        "eitc_passive_income_also_in_earned_income", "month:2026-01:24", [0.0, 0.0]
    )
    assert br.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(385.87, abs=0.1)


def test_short_period_overlap_writes_preserve_existing_annual_marker():
    for short_period in ("2026-01", "2026-01-01", "month:2026-01:12"):
        sim = Simulation(situation=_two_person_overlap_situation())
        sim.set_input(
            "eitc_passive_income_also_in_earned_income", short_period, [0.0, 0.0]
        )
        assert sim.calculate("qualified_business_income_deduction", 2026)[
            0
        ] == pytest.approx(400.0, abs=0.01)


def test_short_period_explicit_marker_keys_canonicalize_across_people():
    for short_key in ("2026-01", "2026-01-01"):
        sit_mk = _two_person_overlap_situation()
        sit_mk["people"]["a"]["eitc_passive_income_also_in_earned_income"] = {2026: 0}
        sit_mk["people"]["a"][
            "eitc_passive_income_also_in_earned_income_is_explicit"
        ] = {short_key: True}
        sim_mk = Simulation(situation=sit_mk)
        assert list(
            sim_mk.calculate(
                "eitc_passive_income_also_in_earned_income_is_explicit", 2026
            )
        ) == [True, True]
        assert sim_mk.calculate("qualified_business_income_deduction", 2026)[
            0
        ] == pytest.approx(385.87, abs=0.1)


def test_branch_delete_overlap_without_period_invalidates_cache_safely():
    sim_br = Simulation(situation=_two_person_overlap_situation())
    br = sim_br.get_branch("b")
    br.set_input("eitc_passive_income_also_in_earned_income", 2026, [0.0, 0.0])
    assert br.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(385.87, abs=0.1)
    br.delete_arrays("eitc_passive_income_also_in_earned_income")
    assert br.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_neutralized_overlap_variable_ignored_on_entity_simulation():
    from policyengine_core.reforms import Reform

    class NeutralizeOverlap(Reform):
        def apply(self):
            self.neutralize_variable("eitc_passive_income_also_in_earned_income")

    sit_neut = _two_person_overlap_situation()
    sit_neut["people"]["a"]["eitc_passive_income_also_in_earned_income"] = {2026: 1_000}
    sim_neut = Simulation(situation=sit_neut, reform=NeutralizeOverlap)
    assert sim_neut.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def _sehi_noncalendar_situation():
    return {
        "people": {
            "a": {
                "employment_income": {2026: 50_000},
                "self_employment_income": {2026: 1_100},
                "partnership_s_corp_income": {2026: 0},
                "partnership_income": {"year:2026-07": 0},
                "partnership_self_employment_net_earnings": {2026: -500},
                "eitc_passive_income_also_in_earned_income": {2026: -500},
                "passive_partnership_s_corp_income": {2026: 0},
                "s_corp_shareholder_medicare_wages": {2026: 1_500},
                "self_employed_health_insurance_premiums": {2026: 100},
                "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
            },
            "b": {"partnership_income": {2026: 0}},
        },
        "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
    }


def test_noncalendar_partnership_zero_and_extract_person_preserve_minimum():
    sim_sehi = Simulation(situation=_sehi_noncalendar_situation())
    assert sim_sehi.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)
    sim_sehi_ex = Simulation(situation=sim_sehi.extract_person(0))
    assert sim_sehi_ex.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_compound_partnership_write_preserves_preexisting_year_provenance():
    sim_sehi = Simulation(situation=_sehi_noncalendar_situation())
    assert sim_sehi.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)
    sim_sehi.set_input("partnership_income", "month:2026-01:24", [0.0, 0.0])
    assert sim_sehi.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_branch_partnership_write_and_delete_invalidate_cache():
    sim_sehi = Simulation(situation=_sehi_noncalendar_situation())
    assert sim_sehi.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)
    br_sehi = sim_sehi.get_branch("explicit_part_zero")
    br_sehi.set_input("partnership_income", 2026, [0.0, 0.0])
    assert br_sehi.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(191.52, abs=0.1)
    # R10 P1 #13: Deleting the partnership override restores $400 immediately.
    br_sehi.delete_arrays("partnership_income", 2026)
    assert br_sehi.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


@pytest.mark.parametrize(
    "case_name,person_inputs",
    [
        (
            "passive_partnership_se",
            {
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 1_000},
                "partnership_income": {2026: 1_000},
                "partnership_self_employment_net_earnings": {2026: 1_000},
                "passive_partnership_s_corp_income": {2026: 1_000},
            },
        ),
        (
            "sstb_se_tax_attribution",
            {
                "employment_income": {2026: 300_000},
                "s_corp_income": {2026: 1_000},
                "sstb_self_employment_income": {2026: 1_000},
            },
        ),
        (
            "exact_fractional_pension",
            {
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 700},
                "self_employment_income": {2026: 100},
                "sstb_self_employment_income": {2026: 201},
                "self_employed_pension_contributions": {2026: 1},
            },
        ),
    ],
)
def test_delegating_qbi_reform_preserves_attribution(case_name, person_inputs):
    sim = Simulation(
        situation=_one_person(person_inputs),
        reform=_make_wrapper_qbi_reform(),
    )
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_half_scaled_pass_through_reform_creates_no_fictitious_active_qbi():
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class HalfPassThroughReform(Reform):
        def apply(self):
            class partnership_s_corp_income(Variable):
                adds = None

                def formula(person, period, parameters):
                    return 0.5 * (
                        person("partnership_income", period)
                        + person("s_corp_income", period)
                    )

            self.update_variable(partnership_s_corp_income)

    sim_half = Simulation(
        situation=_one_person(
            {
                "employment_income": {2026: 50_000},
                "partnership_income": {2026: -2_000},
                "passive_partnership_s_corp_income": {2026: -2_000},
                "rental_income": {2026: 2_000},
                "rental_income_would_be_qualified": {2026: False},
            }
        ),
        reform=HalfPassThroughReform,
    )
    assert sim_half.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)


def _zero_estate_reform_and_situation():
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class ZeroEstateReform(Reform):
        def apply(self):
            class estate_income(Variable):
                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=np.float32)

            self.update_variable(estate_income)

    sit_est = {
        "people": {
            "a": {
                "employment_income": {2026: 50_000},
                "estate_income_would_be_qualified": {2026: True},
                "passive_estate_income": {2026: -1_000},
                "rental_income": {2026: 1_000},
                "rental_income_would_be_qualified": {2026: False},
            },
            "b": {"estate_income": {2026: 0}},
        },
        "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {
            "a": {"members": ["a"], "state_code": {2026: "TX"}},
            "b": {"members": ["b"], "state_code": {2026: "TX"}},
        },
    }
    return ZeroEstateReform, sit_est


def test_zero_estate_reform_extract_person_stays_zero():
    ZeroEstateReform, sit_est = _zero_estate_reform_and_situation()
    sim_est = Simulation(situation=sit_est, reform=ZeroEstateReform)
    assert sim_est.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)
    sim_est_ex = Simulation(
        situation=sim_est.extract_person(0), reform=ZeroEstateReform
    )
    assert sim_est_ex.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)


def test_zero_estate_reform_branch_set_input_invalidates_cache():
    ZeroEstateReform, sit_est = _zero_estate_reform_and_situation()
    sim_est = Simulation(situation=sit_est, reform=ZeroEstateReform)
    br_est = sim_est.get_branch("explicit_estate_zero")
    assert br_est.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)
    br_est.set_input("estate_income", 2026, [0.0, 0.0])
    assert br_est.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


@pytest.mark.parametrize(
    "other_var", ["partnership_s_corp_income", "qualified_business_income"]
)
def test_r10_other_filer_explicit_zero_does_not_create_active_qbi(other_var):
    sit = {
        "people": {
            "a": {
                "age": {2026: 40},
                "employment_income": {2026: 50_000},
                "partnership_income": {2026: -1_000},
                "passive_partnership_s_corp_income": {2026: -1_000},
                "rental_income": {2026: 1_000},
                "rental_income_would_be_qualified": {2026: False},
            },
            "b": {"age": {2026: 40}, other_var: {2026: 0}},
        },
        "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {
            "a": {"members": ["a"], "state_code": {2026: "TX"}},
            "b": {"members": ["b"], "state_code": {2026: "TX"}},
        },
    }
    assert _calc_qbid(sit)[0] == pytest.approx(0.0, abs=0.01)


@pytest.mark.parametrize(
    "extra",
    [
        {
            "self_employed_pension_contributions": {2026: 1.07},
        },
        {
            "s_corp_shareholder_medicare_wages": {2026: 1_500},
            "self_employed_health_insurance_premiums": {2026: 1.07},
            "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
        },
    ],
)
def test_r10_uncapped_cent_denominated_deduction_preserves_minimum(extra):
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "s_corp_income": {2026: 700.07},
            "self_employment_income": {2026: 100},
            "sstb_self_employment_income": {2026: 201},
            **extra,
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_r10_fractional_scorp_sehi_allocations_preserve_joint_minimum():
    sit = {
        "people": {
            "a": {
                "age": {2026: 40},
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 603},
                "passive_partnership_s_corp_income": {2026: 402},
                "s_corp_shareholder_medicare_wages": {2026: 1_500},
                "self_employed_health_insurance_premiums": {2026: 1},
                "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
            },
            "b": {
                "age": {2026: 40},
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 1_200},
                "passive_partnership_s_corp_income": {2026: 400},
                "s_corp_shareholder_medicare_wages": {2026: 1_500},
                "self_employed_health_insurance_premiums": {2026: 1},
                "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
            },
        },
        "tax_units": {"t": {"members": ["a", "b"]}},
        "households": {"h": {"members": ["a", "b"], "state_code": {2026: "TX"}}},
    }
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_r10_redundant_combined_passthrough_preserves_active_minimum():
    sit = _one_person(
        {
            "employment_income": {2026: 300_000},
            "s_corp_income": {2026: 1_000},
            "partnership_income": {2026: 130_100.21},
            "partnership_s_corp_income": {2026: 131_100.21},
            "passive_partnership_s_corp_income": {2026: 130_100.21},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_r10_subcent_passive_income_does_not_round_up_to_threshold():
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "partnership_income": {2026: 1_200},
            "passive_partnership_s_corp_income": {2026: 200.00002},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(240.0, abs=0.01)


def test_r10_zero_qbi_reform_not_mistaken_for_delegating_wrapper():
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class ZeroQBIReform(Reform):
        def apply(self):
            class qualified_business_income(Variable):
                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=np.float32)

            self.update_variable(qualified_business_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "estate_income": {2026: 1_000},
            "estate_income_would_be_qualified": {2026: True},
            "s_corp_income": {2026: 500},
            "partnership_s_corp_income_would_be_qualified": {2026: False},
            "s_corp_shareholder_medicare_wages": {2026: 1_500},
            "self_employed_health_insurance_premiums": {2026: 1_000},
            "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
        }
    )
    sim = Simulation(situation=sit, reform=ZeroQBIReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)


def test_r10_half_passive_estate_reform_creates_no_fictitious_active_qbi():
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class HalfPassiveEstateReform(Reform):
        def apply(self):
            class estate_income(Variable):
                def formula(person, period, parameters):
                    return 0.5 * person("passive_estate_income", period)

            self.update_variable(estate_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "estate_income_would_be_qualified": {2026: True},
            "passive_estate_income": {2026: -2_000},
            "rental_income": {2026: 2_000},
            "rental_income_would_be_qualified": {2026: False},
        }
    )
    sim = Simulation(situation=sit, reform=HalfPassiveEstateReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(0.0, abs=0.01)


def test_r10_component_selective_passthrough_respects_explicit_overlap():
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class PartnershipOnlyReform(Reform):
        def apply(self):
            class partnership_s_corp_income(Variable):
                adds = ["partnership_income"]

            self.update_variable(partnership_s_corp_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "partnership_income": {2026: 1_500},
            "partnership_self_employment_net_earnings": {2026: 1_500},
            "s_corp_income": {2026: 500},
            "passive_partnership_s_corp_income": {2026: 500},
            "eitc_passive_income_also_in_earned_income": {2026: 0},
        }
    )
    sim = Simulation(situation=sit, reform=PartnershipOnlyReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r10_reordered_passthrough_adds_preserves_cent_precision():
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class ReorderedPassThroughReform(Reform):
        def apply(self):
            class partnership_s_corp_income(Variable):
                adds = ["s_corp_income", "partnership_income"]

            self.update_variable(partnership_s_corp_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "partnership_income": {2026: 33_000.06},
            "s_corp_income": {2026: -32_000.06},
        }
    )
    sim = Simulation(situation=sit, reform=ReorderedPassThroughReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r10_half_qbi_reform_excludes_passive_se_tax_when_net_passive_zero():
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "s_corp_income": {2026: 2_000},
            "partnership_income": {2026: 2_000},
            "partnership_self_employment_net_earnings": {2026: 2_000},
            "eitc_passive_income_also_in_earned_income": {2026: 2_000},
            "passive_partnership_s_corp_income": {2026: 0},
        }
    )
    sim = Simulation(situation=sit, reform=_make_half_qbi_reform())
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r10_half_qbi_reform_excludes_passive_scorp_sehi():
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "estate_income": {2026: 2_000},
            "estate_income_would_be_qualified": {2026: True},
            "s_corp_income": {2026: 500},
            "passive_partnership_s_corp_income": {2026: 500},
            "s_corp_shareholder_medicare_wages": {2026: 1_500},
            "self_employed_health_insurance_premiums": {2026: 100},
            "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
        }
    )
    sim = Simulation(situation=sit, reform=_make_half_qbi_reform())
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r10_axis_with_none_period_uses_default_period():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as tbs

    sit = _sehi_noncalendar_situation()
    sit["axes"] = [
        [
            {
                "name": "partnership_income",
                "min": 0,
                "max": 100,
                "count": 2,
                "index": 0,
                "period": None,
            }
        ]
    ]
    sb = SimulationBuilder()
    sb.set_default_period(2027)
    sim = sb.build_from_dict(tbs, sit)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r11_other_filer_combined_zero_does_not_override_explicit_qbi_zero():
    sit = {
        "people": {
            "a": {
                "age": {2026: 40},
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 1_000},
                "qualified_business_income": {2026: 0},
            },
            "b": {
                "age": {2026: 40},
                "partnership_s_corp_income": {2026: 0},
            },
        },
        "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {
            "a": {"members": ["a"], "state_code": {2026: "TX"}},
            "b": {"members": ["b"], "state_code": {2026: "TX"}},
        },
    }
    assert _calc_qbid(sit)[0] == pytest.approx(0.0, abs=0.01)


@pytest.mark.parametrize(
    "ded_var",
    ["self_employed_health_insurance_premiums", "self_employed_pension_contributions"],
)
def test_r11_capped_sehi_and_pension_preserve_exact_1000_minimum(ded_var):
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "self_employment_income": {2026: 800},
            "s_corp_income": {2026: 1_000},
            ded_var: {2026: 1_700},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_r11_identical_direct_qbi_preserves_active_minimum():
    sit = _one_person(
        {
            "employment_income": {2026: 300_000},
            "s_corp_income": {2026: 1_000},
            "partnership_income": {2026: 130_100.21},
            "passive_partnership_s_corp_income": {2026: 130_100.21},
            "qualified_business_income": {2026: 131_100.21},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_r11_fallback_pension_allocation_uses_exact_rational_shares():
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "s_corp_income": {2026: 800},
            "farm_operations_income": {2026: 300},
            "self_employment_income": {2026: -50},
            "sstb_self_employment_income": {2026: 50},
            "self_employed_pension_contribution_ald_person": {2026: 100},
        }
    )
    assert _calc_qbid(sit)[0] == pytest.approx(400.0, abs=0.01)


def test_r11_unrelated_explicit_qbi_zero_does_not_suppress_reformed_qbi():
    sit_half = {
        "people": {
            "a": {
                "age": {2026: 40},
                "employment_income": {2026: 50_000},
                "s_corp_income": {2026: 2_000},
            },
            "b": {
                "age": {2026: 40},
                "qualified_business_income": {2026: 0},
            },
        },
        "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
        "households": {
            "a": {"members": ["a"], "state_code": {2026: "TX"}},
            "b": {"members": ["b"], "state_code": {2026: "TX"}},
        },
    }
    sim_h = Simulation(situation=sit_half, reform=_make_half_qbi_reform())
    assert sim_h.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)

    sit_wrap = {
        **sit_half,
        "people": {
            **sit_half["people"],
            "a": {**sit_half["people"]["a"], "s_corp_income": {2026: 1_000}},
        },
    }
    sim_w = Simulation(situation=sit_wrap, reform=_make_wrapper_qbi_reform())
    assert sim_w.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r11_nonzero_qbi_cap_is_not_mistaken_for_delegating_wrapper():
    from policyengine_core.reforms import Reform
    from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
        qualified_business_income as orig_qbi_var,
    )

    orig_fn = orig_qbi_var.formula

    class Cap900QBIReform(Reform):
        def apply(self):
            class qualified_business_income(Variable):
                def formula(person, period, parameters):
                    return np.minimum(orig_fn(person, period, parameters), 900.0)

            self.update_variable(qualified_business_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "estate_income": {2026: 1_000},
            "estate_income_would_be_qualified": {2026: True},
            "s_corp_income": {2026: 500},
            "partnership_s_corp_income_would_be_qualified": {2026: False},
            "s_corp_shareholder_medicare_wages": {2026: 1_500},
            "self_employed_health_insurance_premiums": {2026: 100},
            "self_employed_health_insurance_plan_business": {2026: "S_CORPORATION"},
        }
    )
    sim = Simulation(situation=sit, reform=Cap900QBIReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(180.0, abs=0.01)


def test_r11_combined_estate_and_qbi_reforms_exclude_passive_estate():
    from policyengine_core.reforms import Reform
    from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
        qualified_business_income as orig_qbi_var,
    )

    orig_fn = orig_qbi_var.formula

    class HalfPassiveEstateAndQBIReform(Reform):
        def apply(self):
            class estate_income(Variable):
                def formula(person, period, parameters):
                    return person("passive_estate_income", period) * 0.5

            class qualified_business_income(Variable):
                def formula(person, period, parameters):
                    return orig_fn(person, period, parameters) * 0.5

            self.update_variable(estate_income)
            self.update_variable(qualified_business_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "passive_estate_income": {2026: 4_000},
            "estate_income_would_be_qualified": {2026: True},
        }
    )
    sim = Simulation(situation=sit, reform=HalfPassiveEstateAndQBIReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(200.0, abs=0.01)


def test_r11_explicit_passive_se_tax_ald_excluded_under_half_qbi_reform():
    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "s_corp_income": {2026: 2_000},
            "partnership_income": {2026: 1_000},
            "partnership_self_employment_net_earnings": {2026: 1_000},
            "passive_partnership_s_corp_income": {2026: 1_000},
            "self_employment_tax_ald_person": {2026: 70.64775085449219},
        }
    )
    sim = Simulation(situation=sit, reform=_make_half_qbi_reform())
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r11_scorp_only_reform_does_not_deduct_excluded_partnership_se_tax():
    from policyengine_core.reforms import Reform

    class SCorpOnlyPTReform(Reform):
        def apply(self):
            class partnership_s_corp_income(Variable):
                adds = ["s_corp_income"]

            self.update_variable(partnership_s_corp_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "s_corp_income": {2026: 1_000},
            "partnership_income": {2026: 2_000},
            "partnership_self_employment_net_earnings": {2026: 2_000},
        }
    )
    sim = Simulation(situation=sit, reform=SCorpOnlyPTReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)


def test_r11_pt_reform_excludes_explicitly_passive_partnership_se_earnings():
    from policyengine_core.reforms import Reform

    class PartSEOnlyPTReform(Reform):
        def apply(self):
            class partnership_s_corp_income(Variable):
                adds = ["partnership_self_employment_net_earnings"]

            self.update_variable(partnership_s_corp_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "partnership_income": {2026: 1_000},
            "partnership_self_employment_net_earnings": {2026: 1_000},
            "passive_partnership_s_corp_income": {2026: 1_000},
            "eitc_passive_income_also_in_earned_income": {2026: 1_000},
        }
    )
    sim = Simulation(situation=sit, reform=PartSEOnlyPTReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(185.87, abs=0.05)


def test_r11_zero_net_partnership_preserves_identified_active_component_under_reform():
    from policyengine_core.reforms import Reform

    class PartOnlyPTReform(Reform):
        def apply(self):
            class partnership_s_corp_income(Variable):
                adds = ["partnership_income"]

            self.update_variable(partnership_s_corp_income)

    sit = _one_person(
        {
            "employment_income": {2026: 50_000},
            "partnership_income": {2026: 0},
            "partnership_self_employment_net_earnings": {2026: 0},
            "passive_partnership_s_corp_income": {2026: -1_000},
            "eitc_passive_income_also_in_earned_income": {2026: -1_000},
            "rental_income": {2026: 1_000},
            "rental_income_would_be_qualified": {2026: False},
        }
    )
    sim = Simulation(situation=sit, reform=PartOnlyPTReform)
    assert sim.calculate("qualified_business_income_deduction", 2026)[
        0
    ] == pytest.approx(400.0, abs=0.01)
