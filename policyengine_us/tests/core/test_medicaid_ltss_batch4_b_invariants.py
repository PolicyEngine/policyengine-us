"""Regression checks for the opt-in Medicaid LTSS financial-threshold screen:
review rounds 45-86.

Moved verbatim from test_medicaid_ltss_financial_invariants.py, which had grown
to over an hour in one file, longer than a CI shard can safely run.
"""

import gc

import numpy as np
import pytest

from policyengine_us import Simulation
from policyengine_us.system import system


_RELEASE_MEM_COUNTER = 0


@pytest.fixture(autouse=True)
def _release_simulation_memory():
    global _RELEASE_MEM_COUNTER
    yield
    _RELEASE_MEM_COUNTER += 1
    if _RELEASE_MEM_COUNTER % 16 == 0:
        gc.collect()
    else:
        gc.collect(1)


PERIOD = "2026-07"
YEAR = "2026"


def _batch4_sim(situation=None, reform=None, **kwargs):
    """Build a Simulation for Batch 4 tests using PolicyEngine US's native
    isolated reform machinery (no custom test-only parameter proxy)."""
    return Simulation(situation=situation, reform=reform, **kwargs)


def test_batch4_round45_regressions():
    """Verify Batch 4 Round-45/46 Core/reform fixes (legacy unmarked NM prior-award padding, adds direct-input precedence, multi-term adds/subtracts cancellation ULP budget including non-CS & refusal exact recovery, defined_for aggregate & historical snapshot reform guards, and AZ nonzero reform default)."""
    from policyengine_core.periods import MONTH, YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #2 (R45): Legacy pre-marker dump (missing marker arrays) treats B's Feb padded -1 as padding, keeping A's Jan $120,000 prior award.
    sim_leg_nm = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-02": 100_000.0
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2026-01": 120_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2026-02": 130_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    sim_leg_nm.delete_arrays("nm_medicaid_ltss_prior_csra_award_explicit_marker")
    assert float(sim_leg_nm.calculate("medicaid_ltss_csra", "2026-02")[0]) == 120_000.0
    assert float(sim_leg_nm.calculate("medicaid_ltss_csra", "2026-02")[1]) == 130_000.0
    del sim_leg_nm

    # P2 #1: Direct input on nested `adds` variable ($150,000.015625) takes precedence over its $150,000.02 formula.
    class _AddsDirectLienReform(Reform):
        def apply(self):
            if "_test_ltss_exact_lien_r45" not in self.variables:

                class _test_ltss_exact_lien_r45(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    label = "Test exact lien r45"

                    def formula(person, period, parameters):
                        return np.full(person.count, 150_000.02, dtype=np.float64)

                if self.get_variable(_test_ltss_exact_lien_r45.__name__) is None:
                    self.add_variable(_test_ltss_exact_lien_r45)
                else:
                    self.update_variable(_test_ltss_exact_lien_r45)

            class medicaid_ltss_home_encumbrances(Variable):
                adds = ["_test_ltss_exact_lien_r45"]

            self.update_variable(medicaid_ltss_home_encumbrances)

    sim_adds_dir = _batch4_sim(
        reform=_AddsDirectLienReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                    "_test_ltss_exact_lien_r45": {PERIOD: 150_000.015625},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    # $902,000.02 - $150,000.015625 = $752,000.004375 > $752,000 -> FAIL!
    assert not bool(
        sim_adds_dir.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )
    del sim_adds_dir

    # P2 #2: adds/subtracts cancellation ($150,000.02 - $148,000.01 = $2,000.01 vs f32 $2,000) preserves exact $2,000.01 -> FAIL.
    class _CancelResReform(Reform):
        def apply(self):
            if "_test_res_add_r45" not in self.variables:

                class _test_res_add_r45(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    label = "Test res add r45"

                    def formula(person, period, parameters):
                        return np.full(person.count, 150_000.02, dtype=np.float64)

                if self.get_variable(_test_res_add_r45.__name__) is None:
                    self.add_variable(_test_res_add_r45)
                else:
                    self.update_variable(_test_res_add_r45)
            if "_test_res_sub_r45" not in self.variables:

                class _test_res_sub_r45(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    label = "Test res sub r45"

                    def formula(person, period, parameters):
                        return np.full(person.count, 148_000.01, dtype=np.float64)

                if self.get_variable(_test_res_sub_r45.__name__) is None:
                    self.add_variable(_test_res_sub_r45)
                else:
                    self.update_variable(_test_res_sub_r45)

            class medicaid_ltss_individual_countable_resources(Variable):
                adds = ["_test_res_add_r45"]
                subtracts = ["_test_res_sub_r45"]

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_cancel = _batch4_sim(
        reform=_CancelResReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {PERIOD: 0.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_cancel.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_cancel

    # P2 #3: Aggregate defined_for reform (flag False -> exact default $125,000.0234375) must not inherit external leaf residual ($125,000.02).
    class _DefinedForSpouseAggReform(Reform):
        def apply(self):
            class medicaid_ltss_community_spouse_countable_resources(Variable):
                defined_for = "medicaid_ltss_home_occupied_by_spouse"
                default_value = 125_000.0234375

            self.update_variable(medicaid_ltss_community_spouse_countable_resources)

    sim_df_sp = _batch4_sim(
        reform=_DefinedForSpouseAggReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_home_occupied_by_spouse": {PERIOD: False},
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 0.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 125_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_df_sp.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_df_sp

    # R46 P2 #1: Historical snapshot resolver honors defined_for on continuing determination.
    class _SnapDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "medicaid_ltss_home_occupied_by_spouse"
                default_value = 0.0

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_snap_df = _batch4_sim(
        reform=_SnapDefinedForReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True,
                        "2026-03": False,
                    },
                    "medicaid_ltss_home_occupied_by_spouse": {
                        "2026-02": False,
                        "2026-03": True,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_snap_df.calculate("medicaid_ltss_csra", "2026-02")[0]
    ) == pytest.approx(32_532, abs=0.01)
    assert float(
        sim_snap_df.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(32_532, abs=0.01)
    del sim_snap_df

    # R46 P2 #2 & #3: Multi-term cancellation ($2,000 + $150,000 + 10*$0.0078125 - $150,000 = $2,000.078125)
    # fails for non-CS applicant AND initial spousal-refusal applicant.
    class _MultiCancelReform(Reform):
        def apply(self):
            for idx in range(10):
                t_name = f"ltss_r46_tiny_{idx}"
                if t_name not in self.variables:

                    class _Tiny(Variable):
                        label = f"R46 tiny {idx}"
                        value_type = float
                        entity = Person
                        definition_period = MONTH
                        default_value = 0.0078125

                    _Tiny.__name__ = t_name
                    if self.get_variable(_Tiny.__name__) is None:
                        self.add_variable(_Tiny)
                    else:
                        self.update_variable(_Tiny)

            if "ltss_r46_base" not in self.variables:

                class ltss_r46_base(Variable):
                    label = "R46 base"
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    default_value = 2_000.0

                if self.get_variable(ltss_r46_base.__name__) is None:
                    self.add_variable(ltss_r46_base)
                else:
                    self.update_variable(ltss_r46_base)

            if "ltss_r46_big" not in self.variables:

                class ltss_r46_big(Variable):
                    label = "R46 big"
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    default_value = 150_000.0

                if self.get_variable(ltss_r46_big.__name__) is None:
                    self.add_variable(ltss_r46_big)
                else:
                    self.update_variable(ltss_r46_big)

            class medicaid_ltss_individual_countable_resources(Variable):
                adds = [
                    "ltss_r46_base",
                    "ltss_r46_big",
                    *[f"ltss_r46_tiny_{idx}" for idx in range(10)],
                ]
                subtracts = ["ltss_r46_big"]

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_mc = _batch4_sim(
        reform=_MultiCancelReform,
        situation={
            "people": {
                "single_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                },
                "refusal_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_community_spouse_refusal_exception": {PERIOD: True},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 500_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["single_a"]},
                "m2": {"members": ["refusal_a"]},
            },
            "households": {
                "h1": {"members": ["single_a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["refusal_a"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert not any(
        sim_mc.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    )
    del sim_mc

    # R46 P2 #4: AZ annual income reconstruction preserves nonzero default_value when defined_for is False.
    class _AzDefaultIncomeReform(Reform):
        def apply(self):
            if "ltss_r46_az_extra" not in self.variables:

                class ltss_r46_az_extra(Variable):
                    label = "R46 AZ extra"
                    value_type = float
                    entity = Person
                    definition_period = PE_YEAR
                    defined_for = "is_blind"
                    default_value = 120.0

                    def formula(person, period, parameters):
                        return 0.0

                if self.get_variable(ltss_r46_az_extra.__name__) is None:
                    self.add_variable(ltss_r46_az_extra)
                else:
                    self.update_variable(ltss_r46_az_extra)

            class ssi_unearned_income(Variable):
                adds = ["taxable_pension_income", "ltss_r46_az_extra"]

            self.update_variable(ssi_unearned_income)

    sim_az_def = _batch4_sim(
        reform=_AzDefaultIncomeReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    # $35,760 / 12 = $2,980 + $120 / 12 = $10 -> $2,990 > $2,982 cap -> FAIL.
    assert not bool(sim_az_def.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_def

    # R47 P1 #1: Legacy unmarked snapshot arrays preserve A's Jan $100k ($50k CSRA) alongside B's Feb $120k ($60k CSRA).
    sim_leg = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-01": "NONE",
                        "2026-02": "NONE",
                        "2026-03": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                        "2026-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True,
                        "2026-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-02": 1,
                        "2026-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True,
                        "2026-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-02": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    sim_leg.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    ).delete_arrays()
    assert list(sim_leg.calculate("medicaid_ltss_csra", "2026-02")) == pytest.approx(
        [50_000.0, 60_000.0]
    )
    assert list(sim_leg.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 60_000.0]
    )
    del sim_leg

    # R47 P2 #1a & #1b: Abolished snapshot uses reformed default_value ($120k -> $60k CSRA);
    # negative numeric defined_for (-1) excludes carried $120k snapshot ($32,532 CSRA).
    from policyengine_core.parameters import Parameter

    class _AbolSnapDefaultReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 120_000.0

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            ab_name = (
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            )
            if ab_name in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.children[ab_name].update(
                    period="year:2026:1", value=True
                )
            else:
                self.parameters.gov.abolitions.add_child(
                    ab_name,
                    Parameter(
                        f"gov.abolitions.{ab_name}",
                        {"values": {"2026-01-01": True}},
                    ),
                )

    sim_ab_def = _batch4_sim(
        reform=_AbolSnapDefaultReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_ab_def.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(60_000.0)
    del sim_ab_def

    class _NegDefinedForSnapReform(Reform):
        def apply(self):
            if "ltss_r47_neg_flag" not in self.variables:

                class ltss_r47_neg_flag(Variable):
                    label = "R47 neg flag"
                    value_type = int
                    entity = Person
                    definition_period = MONTH
                    default_value = -1

                    def formula(person, period, parameters):
                        return np.full(person.count, -1, dtype=np.int32)

                if self.get_variable(ltss_r47_neg_flag.__name__) is None:
                    self.add_variable(ltss_r47_neg_flag)
                else:
                    self.update_variable(ltss_r47_neg_flag)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "ltss_r47_neg_flag"

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_neg_df = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 120_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_neg_df.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(32_532)
    del sim_neg_df

    # R47 P2 #2: Backdated Feb snapshot write on branch invalidates warmed Mar CSRA ($50k -> $55k).
    sim_br_snap = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.02
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    assert float(
        sim_br_snap.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    br_s = sim_br_snap.get_branch("b4_r47_snap")
    del sim_br_snap
    br_s.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "2026-02",
        [110_000.0, 0.0],
    )
    assert float(br_s.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        55_000.0
    )
    del br_s

    # R47 P2 #3: Exact integer reform 2000 + 16777217 - 16777216 = 2001 fails NM $2,000 limit.
    class _IntResReform(Reform):
        def apply(self):
            for vname, val in (
                ("ltss_r47_i1", 2000),
                ("ltss_r47_i2", 16_777_217),
                ("ltss_r47_i3", 16_777_216),
            ):
                if vname not in self.variables:
                    cls = type(
                        vname,
                        (Variable,),
                        {
                            "label": vname,
                            "value_type": int,
                            "entity": Person,
                            "definition_period": MONTH,
                            "default_value": val,
                        },
                    )
                    if self.get_variable(cls.__name__) is None:
                        self.add_variable(cls)
                    else:
                        self.update_variable(cls)

            class medicaid_ltss_individual_countable_resources(Variable):
                adds = ["ltss_r47_i1", "ltss_r47_i2"]
                subtracts = ["ltss_r47_i3"]

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_int_res = _batch4_sim(
        reform=_IntResReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_int_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_int_res

    # R47 P2 #4: AZ root ssi_unearned_income nonzero default_value ($35,880) when defined_for is False.
    class _AzRootDefaultReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                adds = ["taxable_pension_income"]
                defined_for = "is_blind"
                default_value = 35_880.0

            self.update_variable(ssi_unearned_income)

    sim_az_root = _batch4_sim(
        reform=_AzRootDefaultReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert not bool(
        sim_az_root.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_root

    # R47 P2 #7: Plain non-LTSS multidimensional axes invoke np.meshgrid only ONCE.
    mesh_calls = []
    orig_meshgrid = np.meshgrid

    def _counting_meshgrid(*args, **kwargs):
        mesh_calls.append(1)
        return orig_meshgrid(*args, **kwargs)

    np.meshgrid = _counting_meshgrid
    try:
        _batch4_sim(
            situation={
                "people": {"a": {}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "CA"}}},
                "axes": [
                    [
                        {
                            "name": "employment_income",
                            "min": 0,
                            "max": 1000,
                            "count": 5,
                            "period": YEAR,
                        }
                    ],
                    [{"name": "age", "min": 20, "max": 40, "count": 5, "period": YEAR}],
                ],
            }
        )
    finally:
        np.meshgrid = orig_meshgrid
    assert len(mesh_calls) == 1

    # R48 P2 #1: Backdated Feb snapshot write on branch invalidates warmed Mar CSRA
    # AND eligibility ($54k resources flips ineligible -> eligible) even when Mar
    # initial-determination flag is explicitly stored and another applicant supplies
    # a Mar snapshot.
    sim_br_exp = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2026-03": 52_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.02
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        }
    )
    assert float(
        sim_br_exp.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    assert not bool(
        sim_br_exp.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    br_exp = sim_br_exp.get_branch("b4_r48_exp_init")
    del sim_br_exp
    br_exp.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "2026-02",
        [110_000.0, 0.0],
    )
    assert float(br_exp.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        55_000.0
    )
    assert bool(br_exp.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    del br_exp

    # R48 P2 #2: Reformed default_value=$70,000.01 (float32-stored as $70,000.0078125)
    # on snapshot does not replace applicant A's earlier $100,000 legacy unmarked snapshot.
    class _RefDefSnapReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 70_000.01

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_rdef = _batch4_sim(
        reform=_RefDefSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    # Clear markers to test legacy unmarked fallback path.
    sim_rdef.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    )
    assert float(
        sim_rdef.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    del sim_rdef

    # R48 P2 #3: Negative defined_for (-1) must NOT mask an explicit same-month snapshot.
    sim_neg_same = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 120_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_neg_same.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(60_000.0)
    del sim_neg_same

    # R49 P2 #1: Direct child.get_holder(snapshot).set_input("2026-02", ...) invalidates
    # warmed March CSRA/eligibility on the child branch.
    sim_h_br = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 54_000.0},
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        }
    )
    br_h = sim_h_br.get_branch("child_r49")
    assert float(br_h.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        50_000.0
    )
    assert not bool(
        br_h.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    br_h.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    ).set_input("2026-02", [110_000.0, 0.0])
    assert float(br_h.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        55_000.0
    )
    assert bool(br_h.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    del br_h
    assert float(
        sim_h_br.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    del sim_h_br

    # R49 P2 #2: Reformed default $70,000.009 legacy padding compared against raw holder
    # value before precision recovery preserves A's January $100,000.02 snapshot.
    class _Def70000009Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 70_000.009

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_pad009 = _batch4_sim(
        reform=_Def70000009Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.02
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    # Remove modern snapshot row markers to genuinely exercise legacy unmarked padding.
    sim_pad009.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    )
    assert float(
        sim_pad009.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.01, abs=0.01)
    del sim_pad009

    # R50 P2 #3: Explicit $70,000.01 input sharing float32 with reformed $70,000.009 default
    # keeps its explicit snapshot ($35,000.005 CSRA) via stored precision residual.
    sim_exp01 = _batch4_sim(
        reform=_Def70000009Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.02,
                        "2026-03": 70_000.01,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_exp01.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    )
    assert float(
        sim_exp01.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(35_000.005, abs=0.01)
    del sim_exp01

    # R49 P2 #3: Snapshot reform returning None still performs per-applicant carry-forward.
    class _NoneSnapFormulaReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_none_fn = _batch4_sim(
        reform=_NoneSnapFormulaReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    assert float(
        sim_none_fn.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    del sim_none_fn

    # R50 P2 #2: Side-effecting None-returning snapshot reform formula must NOT run or overwrite
    # an explicit March $100,000 snapshot.
    class _SideEffectNoneSnapReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period):
                    person.simulation.set_input(
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                        period,
                        np.full(person.count, 110_000.0, dtype=np.float32),
                    )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_se_snap = _batch4_sim(
        reform=_SideEffectNoneSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 100_000.0
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 54_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_se_snap.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(50_000.0)
    assert not bool(
        sim_se_snap.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    del sim_se_snap

    # R50 P2 #4: Explicit $80,000.02 snapshot & initial=True on month:1989-09:5 retain exact-span
    # precedence over a negative defined_for mask -> preserved CSRA = $40,000.01 (not $30,000).
    class _NegDefinedForSnapReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _neg_snap_gate(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                default_value = -1.0
                label = "Negative gate"

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_neg_snap_gate"

            if "_neg_snap_gate" not in self.variables:
                self.add_variable(_neg_snap_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_span_df = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"1989": "NM", YEAR: "NM"}}
            },
        },
    )
    assert float(
        sim_span_df.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.01, abs=0.01)
    del sim_span_df

    # R51 P2 #1a: Side-effecting None-returning Sept reform must NOT overwrite stored month:1989-09:5 snapshot ($40,000.01).
    class _SideEffectSeptNoneReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period):
                    if str(period) == "1989-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            period,
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_span_se = _batch4_sim(
        reform=_SideEffectSeptNoneReform,
        situation={
            "people": {
                "a": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"1989": "NM", YEAR: "NM"}}
            },
        },
    )
    assert float(
        sim_span_se.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.01, abs=0.01)
    del sim_span_se

    # R51 P2 #1b: adds reform + negative defined_for still honors stored month:1989-09:5 snapshot ($40,000.01).
    class _AddsNegDfSnapReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _neg_adds_gate(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                default_value = -1.0
                label = "Negative adds gate"

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_neg_adds_gate"
                adds = ["medicaid_ltss_individual_countable_resources"]

            if "_neg_adds_gate" not in self.variables:
                self.add_variable(_neg_adds_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_span_adds = _batch4_sim(
        reform=_AddsNegDfSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"1989": "NM", YEAR: "NM"}}
            },
        },
    )
    assert float(
        sim_span_adds.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.01, abs=0.01)
    del sim_span_adds

    # R51 P2 #2: Manual formula probe must NOT bypass an all-negative defined_for gate.
    class _NegDfSideEffectReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _neg_probe_gate(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                default_value = -1.0
                label = "Negative probe gate"

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_neg_probe_gate"

                def formula(person, period):
                    person.simulation.set_input(
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                        period,
                        np.full(person.count, 110_000.0, dtype=np.float32),
                    )
                    return None

            if "_neg_probe_gate" not in self.variables:
                self.add_variable(_neg_probe_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_probe_df = _batch4_sim(
        reform=_NegDfSideEffectReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 54_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_probe_df.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(32_532)
    assert not bool(
        sim_probe_df.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    del sim_probe_df

    # R51 P2 #3: Explicit $70,000.009 snapshot equal to reformed default_value=70_000.009 retains
    # nonzero residual (when legacy markers deleted) and yields $35,000.0045 CSRA -> $40,000 FAIL.
    class _Default70000009Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                default_value = 70_000.009

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_eq_def = _batch4_sim(
        reform=_Default70000009Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.02,
                        "2026-03": 70_000.009,
                    },
                    "medicaid_ltss_countable_resources": {"2026-03": 40_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_eq_def.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker"
    ).delete_arrays()
    assert float(
        sim_eq_def.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(35_000.0045, abs=0.01)
    assert not bool(
        sim_eq_def.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    del sim_eq_def

    # R52 P2 #1: Side-effecting None-returning reform storing $100,000 in Sept
    # updates an unresolved row with an Aug $80,000 input to $50,000 CSRA,
    # while still preserving an exact-span row captured before the probe.
    class _SideEffectSeptSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula_1989_09_01(person, period, parameters):
                    if str(period) == "1989-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            "1989-09",
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_se_refresh = _batch4_sim(
        reform=_SideEffectSeptSnapReform,
        situation={
            "people": {
                "aug_row": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "1989-09": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"1989-09": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "1989-09": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "1989-09": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-09": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "1989-08": 80_000.0,
                    },
                },
                "span_row": {
                    "age": {"1989": 38, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"1989": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "1989-09": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"1989-09": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "1989-09": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "1989-09": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["aug_row"]},
                "m2": {"members": ["span_row"]},
            },
            "households": {
                "h1": {
                    "members": ["aug_row"],
                    "state_code": {"1989": "NM", YEAR: "NM"},
                },
                "h2": {
                    "members": ["span_row"],
                    "state_code": {"1989": "NM", YEAR: "NM"},
                },
            },
        },
    )
    csra_se = sim_se_refresh.calculate("medicaid_ltss_csra", "2026-01")
    del sim_se_refresh
    assert float(csra_se[0]) == pytest.approx(50_000.0, abs=0.01)
    assert float(csra_se[1]) == pytest.approx(40_000.0, abs=0.01)

    # R52 P2 #2: Public CSRA formula and Batch 4 helper do not eagerly read
    # snapshot before the all-negative defined_for gate.
    sim_no_eager = _batch4_sim(
        reform=_NegDefinedForSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: -1.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
        trace=True,
    )
    assert float(
        sim_no_eager.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(32_532, abs=0.01)

    def _collect_trace_names(nodes):
        names = []
        for node in nodes:
            names.append(getattr(node, "name", None))
            names.extend(_collect_trace_names(getattr(node, "children", [])))
        return names

    snap_trace_hits = [
        name
        for name in _collect_trace_names(sim_no_eager.tracer.trees)
        if name
        == "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    ]
    assert (
        sim_no_eager.get_holder(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
        ).get_array(PERIOD)
        is None
    )
    del sim_no_eager
    assert not snap_trace_hits

    # R53 P2 #1a: Post-probe None-returning reform inserting older July $100k
    # must NOT displace newer August $80k; R53 P2 #1b: overwriting August
    # itself with $100k refreshes unlocked row to $100k.
    class _InsertJulySnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "2026-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            "2026-07",
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_1a = _batch4_sim(
        reform=_InsertJulySnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-09": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-09": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-08": 80_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r53_1a.calculate("medicaid_ltss_csra", "2026-09")[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    del sim_r53_1a

    class _OverwriteAugSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "2026-09":
                        person.simulation.set_input(
                            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                            "2026-08",
                            np.full(person.count, 100_000.0, dtype=np.float32),
                        )
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_1b = _batch4_sim(
        reform=_OverwriteAugSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-09": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-09": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-08": 80_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r53_1b.calculate("medicaid_ltss_csra", "2026-09")[0]
    ) == pytest.approx(50_000.0, abs=0.01)
    del sim_r53_1b

    # R53 P2 #2: Florida-only population skips unused snapshot & Batch 4 helper.
    class _RaisingSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    raise RuntimeError("Snapshot must not be evaluated for FL-only")

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_fl = _batch4_sim(
        reform=_RaisingSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "FL"}}},
        },
    )
    assert float(
        sim_r53_fl.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(162_660, abs=0.01)
    del sim_r53_fl

    # R53 P2 #3: Stateful AZ snapshot reform evaluated once -> $80k -> $40k CSRA.
    r53_calls = {"n": 0}

    class _StatefulOnceSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r53_calls["n"] += 1
                    val = 80_000.0 if r53_calls["n"] == 1 else 100_000.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r53_once = _batch4_sim(
        reform=_StatefulOnceSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r53_once.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    del sim_r53_once
    assert r53_calls["n"] == 1

    # R54 P2 #1: Mixed AZ/TX with None-returning snapshot reform where TX's August
    # $100,000 warms Core's carry cache must NOT overwrite AZ's July $80,000 -> $40,000 CSRA.
    class _NoneSnapReformR54(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_1 = _batch4_sim(
        reform=_NoneSnapReformR54,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-08": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 80_000.0
                    },
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-08": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-08": 100_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    assert float(
        sim_r54_1.calculate("medicaid_ltss_csra", "2026-08")[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    del sim_r54_1

    # R54 P2 #2: Probe honors same-period input written by reform ($100k written,
    # $80k returned -> $50k CSRA matching direct Core).
    class _WriteSamePeriodSnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    person.simulation.set_input(
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                        period,
                        np.full(person.count, 100_000.0, dtype=np.float32),
                    )
                    return np.full(person.count, 80_000.0, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_2 = _batch4_sim(
        reform=_WriteSamePeriodSnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r54_2.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    del sim_r54_2

    # R54 P2 #3: Stateful reform returning None on first call and $100k thereafter
    # runs strictly ONCE and returns $32,532 floor (not $50k).
    r54_none_calls = {"n": 0}

    class _NoneFirstThen100kReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r54_none_calls["n"] += 1
                    if r54_none_calls["n"] == 1:
                        return None
                    return np.full(person.count, 100_000.0, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_3 = _batch4_sim(
        reform=_NoneFirstThen100kReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r54_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        32_532, abs=0.01
    )
    del sim_r54_3
    assert r54_none_calls["n"] == 1

    # R54 P2 #4: Exact float64 snapshot reform ($80,000.04) allows exact $42,000.02
    # initial resources in medicaid_ltss_csra_resource_eligible even after public CSRA.
    class _Exact80000_04SnapReform(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return np.full(person.count, 80_000.04, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_4 = _batch4_sim(
        reform=_Exact80000_04SnapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 42_000.02},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    _ = sim_r54_4.calculate("medicaid_ltss_csra", PERIOD)
    assert bool(sim_r54_4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_r54_4

    # R54 P2 #5: Raising snapshot reform does NOT abort public CSRA for AZ without
    # community spouse ($0) or continuing NM with explicit $45,000 prior award.
    class _RaisingSnapReformR54(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    raise RuntimeError("snapshot should not be called")

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r54_5_az = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r54_5_az.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    del sim_r54_5_az

    sim_r54_5_nm = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {PERIOD: 45_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(
        sim_r54_5_nm.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(45_000.0, abs=0.01)
    del sim_r54_5_nm

    # R55 P2 #1: apply_reform invalidates the snapshot probe cache on both
    # variable replacement ($80,000.04 -> $100,000) and parameter edits.
    _snap_name_r55 = (
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    )

    class _Snap80000_04ExactR55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                return np.full(person.count, 80_000.04, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "80000.04 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    class _Snap100000ExactR55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                return np.full(person.count, 100_000.0, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "100000 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    sim_r55_1 = _batch4_sim(
        reform=_Snap80000_04ExactR55,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r55_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.02, abs=0.01
    )
    sim_r55_1.apply_reform(_Snap100000ExactR55)
    assert float(sim_r55_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    del sim_r55_1

    # R55 P2 #2: Mixed AZ/TX evaluates a reformed snapshot formula strictly once
    # (both returning $80k-first/$100k-second and None-first/$100k-second).
    calls_r55_2a = [0]

    class _Stateful80Then100R55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                calls_r55_2a[0] += 1
                val = 80_000.0 if calls_r55_2a[0] == 1 else 100_000.0
                return np.full(person.count, val, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "stateful 80/100 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    sim_r55_2a = _batch4_sim(
        reform=_Stateful80Then100R55,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_2a = sim_r55_2a.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r55_2a
    assert calls_r55_2a[0] == 1
    assert float(csra_2a[0]) == pytest.approx(40_000.0, abs=0.01)
    assert float(csra_2a[1]) == pytest.approx(40_000.0, abs=0.01)

    calls_r55_2b = [0]

    class _StatefulNoneThen100R55(Reform):
        def apply(self):
            def _f(person, period, parameters):
                calls_r55_2b[0] += 1
                if calls_r55_2b[0] == 1:
                    return None
                return np.full(person.count, 100_000.0, dtype=np.float64)

            v_cls = type(
                _snap_name_r55,
                (Variable,),
                {
                    "value_type": float,
                    "entity": Person,
                    "label": "stateful None/100 snap R55",
                    "definition_period": MONTH,
                    "default_value": 0.0,
                    "formula": staticmethod(_f),
                },
            )
            self.update_variable(v_cls)

    sim_r55_2b = _batch4_sim(
        reform=_StatefulNoneThen100R55,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_2b = sim_r55_2b.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r55_2b
    assert calls_r55_2b[0] == 1
    assert float(csra_2b[0]) == pytest.approx(32_532, abs=0.01)
    assert float(csra_2b[1]) == pytest.approx(32_532, abs=0.01)

    # R55 P2 #3: Pre-MCCA NM with a community spouse and no prior award never
    # evaluates the unused snapshot (even under a raising snapshot reform).
    sim_r55_3 = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(sim_r55_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        0.0, abs=0.01
    )
    del sim_r55_3

    # R56 P2 #1: Parameter-only apply_reform followed by direct snapshot lookup
    # before recalculating CSRA must invalidate the probe cache and return $50,000.02.
    class _ParamSnapReformR56(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter
            from policyengine_core.variables import Variable

            def _add_p(parameters):
                if "test_r56_snap_amt" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "test_r56_snap_amt",
                        Parameter(
                            "test_r56_snap_amt",
                            {"values": {"2026-01-01": 80_000.04}},
                        ),
                    )
                return parameters

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        float(parameters(period).gov.test_r56_snap_amt),
                        dtype=np.float32,
                    )

            self.modify_parameters(_add_p)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    class _RaiseSnapParamReformR56(Reform):
        def apply(self):
            def _mod_p(parameters):
                parameters.gov.test_r56_snap_amt.update(
                    period="year:2026:1", value=100_000.04
                )
                return parameters

            self.modify_parameters(_mod_p)

    sim_r56_1 = _batch4_sim(
        reform=_ParamSnapReformR56,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r56_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.02, abs=0.01
    )
    sim_r56_1.apply_reform(_RaiseSnapParamReformR56)
    _ = sim_r56_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert float(sim_r56_1.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.02, abs=0.01
    )
    del sim_r56_1

    # R56 P2 #2: None-returning snapshot probe with defined_for excluding TX
    # populates TX cache with default_value ($0 -> $32,532 floor), NOT unmasked $100,000.
    class _NoneDefinedForAzReformR56(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class _only_az_r56(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Only AZ mask"

                def formula(person, period, parameters):
                    st = person.household("state_code", period)
                    return st == st.possible_values.AZ

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_only_az_r56"

                def formula(person, period, parameters):
                    return None

            if "_only_az_r56" not in self.variables:
                self.add_variable(_only_az_r56)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r56_2 = _batch4_sim(
        reform=_NoneDefinedForAzReformR56,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 80_000.0
                    },
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_r56_2 = sim_r56_2.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r56_2
    assert float(csra_r56_2[0]) == pytest.approx(40_000.0, abs=0.01)
    assert float(csra_r56_2[1]) == pytest.approx(32_532, abs=0.01)

    # R56 P2 #3: Continuing pre-MCCA NM with a recorded 1989-09 initial determination
    # never invokes the historical snapshot formula (even in mixed AZ/NM sim).
    sim_r56_3 = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "nm_pre": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-09": True,
                        PERIOD: False,
                    },
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 1_999.0},
                }
            },
            "marital_units": {"m": {"members": ["nm_pre"]}},
            "households": {"h": {"members": ["nm_pre"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert float(sim_r56_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        0.0, abs=0.01
    )
    assert bool(sim_r56_3.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_r56_3

    # R57 P2 #1 & #2: Tracing-enabled CSRA + resource eligibility and sparse same-month
    # TX input each invoke a stateful snapshot formula at most once so AZ at $42,000 passes.
    _r57_calls = {"n": 0}

    class _StatefulSnapOnceR57(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    _r57_calls["n"] += 1
                    val = 80_000.0 if _r57_calls["n"] == 1 else 0.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    _r57_calls["n"] = 0
    sim_r57_trace = _batch4_sim(
        trace=True,
        reform=_StatefulSnapOnceR57,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 40_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r57_trace.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    assert bool(
        sim_r57_trace.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_r57_trace
    assert _r57_calls["n"] == 1

    _r57_calls["n"] = 0
    sim_r57_sparse = _batch4_sim(
        reform=_StatefulSnapOnceR57,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 40_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 120_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    assert float(
        sim_r57_sparse.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(40_000.0, abs=0.01)
    assert bool(
        sim_r57_sparse.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_r57_sparse
    assert _r57_calls["n"] == 1

    # R57 P2 #3: None-returning snapshot reform with older TX ($100k in May) and later
    # AZ-only ($80k in June) keeps TX CSRA at $32,532 floor regardless of call order.
    class _NoneSnapReformR57(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r57_none = _batch4_sim(
        reform=_NoneSnapReformR57,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 80_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-05": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_r57_none = sim_r57_none.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r57_none
    assert float(csra_r57_none[0]) == pytest.approx(40_000.0, abs=0.01)
    assert float(csra_r57_none[1]) == pytest.approx(32_532, abs=0.01)

    # R57 P2 #4 & #5: Continuing row without community spouse (1989-09), continuing NM
    # with unambiguous 1989-08 pre-MCCA history (no flag), and flagged pre-MCCA NM mixed
    # with explicit-snapshot AZ all avoid invoking a raising snapshot formula.
    sim_r57_no_raise = _batch4_sim(
        reform=_RaisingSnapReformR54,
        situation={
            "people": {
                "az_no_cs": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-09": True,
                        PERIOD: False,
                    },
                },
                "az_with_snap": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 100_000.0
                    },
                },
                "nm_aug89": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "1989-08": True,
                        PERIOD: False,
                    },
                },
                "nm_flagged": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_no_cs"]},
                "m2": {"members": ["az_with_snap"]},
                "m3": {"members": ["nm_aug89"]},
                "m4": {"members": ["nm_flagged"]},
            },
            "households": {
                "h1": {"members": ["az_no_cs"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["az_with_snap"], "state_code": {YEAR: "AZ"}},
                "h3": {"members": ["nm_aug89"], "state_code": {YEAR: "NM"}},
                "h4": {"members": ["nm_flagged"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    csra_r57_nr = sim_r57_no_raise.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r57_no_raise
    assert list(csra_r57_nr) == pytest.approx([0.0, 50_000.0, 0.0, 0.0], abs=0.01)

    # R58 P2 #1: Direct snapshot read before CSRA (with trace=True and trace=False) reuses Core cache instead of invoking stateful snap_fn twice.
    r58_calls = []

    class _StatefulSnapR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r58_calls.append(str(period))
                    val = 80_000.0 if len(r58_calls) == 1 else 0.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    for tr_flag in (False, True):
        r58_calls.clear()
        sim_r58_1 = _batch4_sim(
            reform=_StatefulSnapR58,
            trace=tr_flag,
            situation={
                "people": {
                    "az": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    }
                },
                "marital_units": {"m": {"members": ["az"]}},
                "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
            },
        )
        assert float(
            sim_r58_1.calculate(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                PERIOD,
            )[0]
        ) == pytest.approx(80_000.0, abs=0.01)
        assert float(
            sim_r58_1.calculate("medicaid_ltss_csra", PERIOD)[0]
        ) == pytest.approx(40_000.0, abs=0.01)
        assert len(r58_calls) == 1

    # R58 P2 #2: None-returning snapshot fallback honors calculate_output exclusion (no carry -> TX $32,532 floor, not $50k) and uprating.
    class _NoneWithCalcOutR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def calculate_output(sim, var, p):
                    return sim.calculate(var, p)

                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_2a = _batch4_sim(
        reform=_NoneWithCalcOutR58,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    assert list(sim_r58_2a.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532, 32_532], abs=0.01
    )
    del sim_r58_2a

    class _NoneWithUpratingR58(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            class _SnapUpratedBase(Variable):
                uprating = "gov.test_r58_snap_double"

            _SnapUpratedBase.__name__ = (
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            )

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    return None

            def _add_p(parameters):
                if "test_r58_snap_double" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "test_r58_snap_double",
                        Parameter(
                            "test_r58_snap_double",
                            {"values": {"2025-01-01": 1.0, "2026-01-01": 2.0}},
                        ),
                    )
                return parameters

            self.modify_parameters(_add_p)
            self.update_variable(_SnapUpratedBase)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_2b = _batch4_sim(
        reform=_NoneWithUpratingR58,
        situation={
            "people": {
                "az": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 50_000.0
                    },
                },
                "tx": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 50_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {"2025": "AZ", YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {"2025": "TX", YEAR: "TX"}},
            },
        },
    )
    assert list(sim_r58_2b.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [50_000.0, 50_000.0], abs=0.01
    )
    del sim_r58_2b

    # R58 P2 #3: Historical fallback respects active_rows (explicit AZ month:1989-09:5 + inactive pre-MCCA NM row never invokes raising Sept formula).
    class _RaiseSept89SnapR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "1989-09":
                        raise AssertionError("raising Sept 1989 formula called")
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_3 = _batch4_sim(
        reform=_RaiseSept89SnapR58,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "month:1989-09:5": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "month:1989-09:5": 80_000.0
                    },
                },
                "nm_pre": {
                    "age": {YEAR: 88},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "nm_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["nm_pre"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["nm_pre"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(sim_r58_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [40_000.0, 0.0], abs=0.01
    )
    del sim_r58_3

    # R58 P2 #4: Historical scan runs newest-first so a newer June explicit snapshot ($80k -> $40k) skips a superseded raising January formula.
    class _RaiseJan26SnapR58(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    if str(period) == "2026-01":
                        raise AssertionError("superseded January formula called")
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r58_4 = _batch4_sim(
        reform=_RaiseJan26SnapR58,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True,
                        "2026-06": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 80_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r58_4.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.0, abs=0.01
    )
    del sim_r58_4

    # R59 P2 #1a & #1b: Direct prior read of snapshot must NOT (a) treat Core-carried June
    # array under a None-returning reform as a formula result (AZ keeps $100k May -> $50k CSRA),
    # nor (b) lose float64 precision on an actual $200,000.02 formula result ($102,000.01 passes).
    r59_none_calls = [0]

    class _NoneSnapR59(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r59_none_calls[0] += 1
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r59_2a = _batch4_sim(
        reform=_NoneSnapR59,
        situation={
            "people": {
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 20_000.0
                    },
                },
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-05": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["tx"]}, "m2": {"members": ["az"]}},
            "households": {
                "h1": {"members": ["tx"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_r59_2a.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert float(
        sim_r59_2a.calculate("medicaid_ltss_csra", PERIOD)[1]
    ) == pytest.approx(50_000.0, abs=0.01)
    del sim_r59_2a
    assert r59_none_calls[0] == 1

    r59_f64_calls = [0]

    class _ExactF64SnapR59(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    r59_f64_calls[0] += 1
                    return np.full(person.count, 200_000.02, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r59_2b = _batch4_sim(
        reform=_ExactF64SnapR59,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 102_000.01
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_r59_2b.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert bool(sim_r59_2b.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_r59_2b
    assert r59_f64_calls[0] == 1

    # R59 P2 #2: Uprating candidate (Dec $50k * 2x = $100k -> CSRA $50k) beats Jul-Aug
    # multi-month carry span ($160k -> $80k) when CSRA runs first.
    class _UprateBeatsSpanR59(Reform):
        def apply(self):
            def _add_idx(parameters):
                if "r59_snap_idx" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "r59_snap_idx",
                        Parameter(
                            "gov.r59_snap_idx",
                            data={"values": {"2025-12-01": 1.0, "2026-07-01": 2.0}},
                        ),
                    )
                return parameters

            self.modify_parameters(_add_idx)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                uprating = "gov.r59_snap_idx"

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r59_3 = _batch4_sim(
        reform=_UprateBeatsSpanR59,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 50_000.0,
                        "month:2026-07:2": 160_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_r59_3.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    del sim_r59_3

    # R59 P2 #3: Running CSRA with a None-returning reform and no snapshot inputs leaves
    # July uncached so a later June $100,000 input makes July snapshot return $100,000.
    sim_r59_4 = _batch4_sim(
        reform=_NoneSnapR59,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_r59_4.calculate("medicaid_ltss_csra", PERIOD)
    sim_r59_4.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        "2026-06",
        [100_000.0],
    )
    assert float(
        sim_r59_4.calculate(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            PERIOD,
        )[0]
    ) == pytest.approx(100_000.0, abs=0.01)


def test_batch4_round60_regressions():
    """Verify Batch 4 Round-60 and Round-61 reform, cache, drop, and branch regressions."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # R60 P2 #1: Mixed defined_for mask on stateful snapshot reform must NOT re-evaluate after direct read.
    df_calls = [0]

    class _MixedDefinedForSnapR60(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_blind"
                default_value = 0.0
                label = "Stateful defined_for snap R60"

                def formula(person, period, parameters):
                    df_calls[0] += 1
                    val = 200_000.02 if df_calls[0] == 1 else 80_000.0
                    return np.full(person.count, val, dtype=np.float64)

            self.replace_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_p2_1 = _batch4_sim(
        reform=_MixedDefinedForSnapR60,
        situation={
            "people": {
                "az_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "az_other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_blind"]},
                "m2": {"members": ["az_other"]},
            },
            "households": {
                "h1": {"members": ["az_blind"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["az_other"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_p2_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_df = sim_p2_1.calculate("medicaid_ltss_csra", PERIOD)
    del sim_p2_1
    assert df_calls[0] == 1
    assert float(csra_df[0]) == pytest.approx(100_000.01, abs=0.01)

    # P2 #2: drop_computed_arrays() invalidates cached None outcomes so stateful reform re-evaluates.
    drop_calls = [0]

    class _DropNoneSnapR60(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    drop_calls[0] += 1
                    if drop_calls[0] == 1:
                        return None
                    return np.full(person.count, 80_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_p2_2 = _batch4_sim(
        reform=_DropNoneSnapR60,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["az"]}},
            "households": {"h": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(sim_p2_2.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0, abs=0.01
    )
    sim_p2_2.drop_computed_arrays()
    assert float(sim_p2_2.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        40_000.0, abs=0.01
    )
    del sim_p2_2

    # P2 #3: Mixed AZ/TX CSRA after direct uncached None read uses one consistent outcome ($32,532 for both).
    mix_calls = [0]

    class _MixNoneSnapR60(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    mix_calls[0] += 1
                    if mix_calls[0] == 1:
                        return None
                    return np.full(person.count, 200_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_p2_3 = _batch4_sim(
        reform=_MixNoneSnapR60,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_p2_3.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_mix = sim_p2_3.calculate("medicaid_ltss_csra", PERIOD)
    del sim_p2_3
    assert mix_calls[0] == 1
    assert float(csra_mix[0]) == pytest.approx(32_532, abs=0.01)
    assert float(csra_mix[1]) == pytest.approx(32_532, abs=0.01)

    # P2 #4: Complete annual ssi_unearned_income override ($12,000) does NOT evaluate raising pension source.
    class _RaisingPensionR60(Reform):
        def apply(self):
            class taxable_private_pension_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "Raising pension R60"

                def formula(person, period, parameters):
                    raise RuntimeError("unused pension source should not be evaluated")

            self.replace_variable(taxable_private_pension_income)

    sim_p2_4 = _batch4_sim(
        reform=_RaisingPensionR60,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_p2_4.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    del sim_p2_4

    # R61 P2 #1: Dropping child branch's computed arrays preserves parent's snapshot record.
    child_calls = [0]

    class _ChildDropSnapR61(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    child_calls[0] += 1
                    if child_calls[0] == 1:
                        return None
                    return np.full(person.count, 200_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r61_1 = _batch4_sim(
        reform=_ChildDropSnapR61,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r61_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    child_br = sim_r61_1.get_branch("child_r61")
    child_br.drop_computed_arrays()
    # R62 P2 #2: Nested child->default branch drop must NOT evict root's probe record.
    child_br.get_branch("default").drop_computed_arrays()
    del child_br
    parent_csra = sim_r61_1.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r61_1
    assert list(np.round(parent_csra, 2)) == [32_532, 32_532]

    # R61 P2 #2: Blacklisted + cache opt-out preserves carried June $100,000 snapshot for AZ & TX.
    opt_calls = [0]

    class _OptOutCarrySnapR61(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    opt_calls[0] += 1
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r61_2 = _batch4_sim(
        reform=_OptOutCarrySnapR61,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r61_2.opt_out_cache = True
    sim_r61_2.tax_benefit_system.cache_blacklist = {
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    }
    sim_r61_2.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_opt = sim_r61_2.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r61_2
    assert list(np.round(csra_opt, 2)) == [50_000.0, 50_000.0]

    # R62 P2 #1: Blacklisted on tax_benefit_system with defined_for masks out TX ($32,532)
    # and keeps AZ ($50,000), and uprating still runs when calculate_output is set.
    class _DefinedForOptOutSnapR62(Reform):
        def apply(self):
            class is_az_snap_r62(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "AZ snapshot defined_for R62"

                def formula(person, period, parameters):
                    st = person.household("state_code", period)
                    return st == st.possible_values.AZ

            if "is_az_snap_r62" not in self.variables:
                self.add_variable(is_az_snap_r62)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "is_az_snap_r62"

                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r62_df = _batch4_sim(
        reform=_DefinedForOptOutSnapR62,
        situation={
            "people": {
                "az": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
                "tx": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 100_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["az"]}, "m2": {"members": ["tx"]}},
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r62_df.opt_out_cache = True
    sim_r62_df.tax_benefit_system.cache_blacklist = {
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    }
    sim_r62_df.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    csra_r62_df = sim_r62_df.calculate("medicaid_ltss_csra", PERIOD)
    del sim_r62_df
    assert list(np.round(csra_r62_df, 2)) == [50_000.0, 32_532]

    # R61 P2 #3: Mixed annual ssi_unearned_income override ($12,000) + monthly reported ($500)
    # must NOT evaluate raising pension reform.
    sim_r61_3 = _batch4_sim(
        reform=_RaisingPensionR60,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 12_000.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    gu_r61 = sim_r61_3.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    assert list(np.round(gu_r61, 2)) == [1_000.0, 500.0]
    # R62 P2 #3: Countable income must also skip unused raising pension reform.
    ci_r62 = sim_r61_3.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    del sim_r61_3
    assert list(np.round(ci_r62, 2)) == [1_000.0, 500.0]

    # R61 P2 #4: Delegating gross earned reform still applies 0.9235 NESE factor in AZ/TN/NM.
    class _DelegateGrossEarnedR61(Reform):
        def apply(self):
            base_ge = self.variables["medicaid_ltss_gross_earned_income"]
            base_fn = base_ge.get_formula("2026-07")

            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return base_fn(person, period, parameters)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r61_4 = _batch4_sim(
        reform=_DelegateGrossEarnedR61,
        situation={
            "people": {
                k: {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "self_employment_income": {YEAR: 36_000.0},
                }
                for k in ("az", "tn", "nm")
            },
            "marital_units": {
                "m1": {"members": ["az"]},
                "m2": {"members": ["tn"]},
                "m3": {"members": ["nm"]},
            },
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
                "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(
        sim_r61_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, True]
    for idx in range(3):
        assert float(
            sim_r61_4.calculate("medicaid_ltss_gross_earned_income", PERIOD)[idx]
        ) == pytest.approx(2_770.50, abs=0.02)
    del sim_r61_4

    # R63 P1 #1: Qualified dependent-care salary reduction ($1,200 inside $36,000 employment_income)
    # is excluded from FICA & SSI countable wages (42 U.S.C. § 409(a)(15), SSA POMS SI 00820.102)
    # in BOTH baseline and delegating gross-earned reform -> $2,900/mo <= $2,982 -> True.
    dep_care_sit = {
        "people": {
            k: {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "employment_income": {YEAR: 36_000.0},
                "dependent_care_employer_benefits": {YEAR: 1_200.0},
            }
            for k in ("az", "tn", "nm")
        },
        "marital_units": {
            "m1": {"members": ["az"]},
            "m2": {"members": ["tn"]},
            "m3": {"members": ["nm"]},
        },
        "households": {
            "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
            "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
        },
    }
    for ref_opt in (None, _DelegateGrossEarnedR61):
        sim_r62_4 = _batch4_sim(reform=ref_opt, situation=dep_care_sit)
        assert list(
            sim_r62_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [True, True, True]
        for idx in range(3):
            assert float(
                sim_r62_4.calculate("medicaid_ltss_gross_earned_income", PERIOD)[idx]
            ) == pytest.approx(2_900.0, abs=0.02)
            assert float(
                sim_r62_4.calculate(
                    "medicaid_ltss_individual_countable_income", PERIOD
                )[idx]
            ) == pytest.approx(2_900.0, abs=0.02)


def test_batch4_round63_regressions():
    """Verify Batch 4 Round-63 fixes (P1 #1 dependent-care exclusion, P2 #2 blacklisted finite snapshot evaluated once, P2 #3 child branch inherits root snapshot without re-running formula, P2 #4 delegating gross-earned exact float64 precision at $2,982 cap, P2 #5 NM singleton nm_medicaid_ltss_is_married community-property income)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person

    # P2 #2: Blacklisted stateful finite snapshot runs ONCE across mixed AZ/TX CSRA calculation.
    calls_bl = [0]

    class _StatefulSnapR63(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_bl[0] += 1
                    val = 200_000.0 if calls_bl[0] == 1 else 80_000.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            self.cache_blacklist = {
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            }

    sim_bl = _batch4_sim(
        reform=_StatefulSnapR63,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    csra_bl = sim_bl.calculate("medicaid_ltss_csra", PERIOD)
    assert calls_bl[0] == 1
    assert float(csra_bl[0]) == pytest.approx(100_000.0, abs=0.01)
    assert float(csra_bl[1]) == pytest.approx(100_000.0, abs=0.01)
    del sim_bl

    # P2 #3: Child branch reuses root's cached snapshot without re-running stateful formula.
    calls_ch = [0]

    class _StatefulSnapChildR63(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_ch[0] += 1
                    val = 200_000.0 if calls_ch[0] == 1 else 80_000.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_root = _batch4_sim(
        reform=_StatefulSnapChildR63,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m1": {"members": ["az_p"]}},
            "households": {"h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_root.calculate(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            PERIOD,
        )[0]
    ) == pytest.approx(200_000.0, abs=0.01)
    child = sim_root.get_branch("child_r63")
    assert float(
        child.calculate(
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
            PERIOD,
        )[0]
    ) == pytest.approx(200_000.0, abs=0.01)
    assert float(child.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0, abs=0.01
    )
    assert calls_ch[0] == 1
    del child, sim_root

    # P2 #4: Unchanged delegating gross-earned reform preserves exact float64 ($2,982.0000446 -> False)
    # on $35,400 wages + $415.81 Schedule C profit across AZ, TN, and NM.
    class _DelegateGrossEarnedR63(Reform):
        def apply(self):
            orig = self.variables["medicaid_ltss_gross_earned_income"].get_formula(
                PERIOD
            )

            class medicaid_ltss_gross_earned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return orig(person, period, parameters)

            self.update_variable(medicaid_ltss_gross_earned_income)

    cap_sit = {
        "people": {
            k: {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "employment_income": {YEAR: 35_400.0},
                "self_employment_income": {YEAR: 415.81},
            }
            for k in ("az", "tn", "nm")
        },
        "marital_units": {
            "m1": {"members": ["az"]},
            "m2": {"members": ["tn"]},
            "m3": {"members": ["nm"]},
        },
        "households": {
            "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
            "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
        },
    }
    for ref_opt in (None, _DelegateGrossEarnedR63):
        sim_cap = _batch4_sim(reform=ref_opt, situation=cap_sit)
        assert list(
            sim_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [False, False, False]
        del sim_cap

    # R64 P2 #1: opt_out_cache=True + blacklisted snapshot executes formula once across
    # direct CSRA and resource-eligibility calculations ($200,000.006 -> [True, True]).
    calls_bl64 = [0]

    class _StatefulSnapR64OptOut(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_bl64[0] += 1
                    val = 200_000.006 if calls_bl64[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            self.cache_blacklist = {
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
            }

    sim_bl64 = _batch4_sim(
        reform=_StatefulSnapR64OptOut,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 102_000.0},
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 102_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_bl64.opt_out_cache = True
    assert list(
        sim_bl64.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert calls_bl64[0] == 1
    del sim_bl64

    # R64 P2 #2: Grandchild inherits child's recomputed exact64 ($199,999.994 -> False)
    # rather than root's same-float32 $200,000.006 (-> True), and clone_system=True
    # child reuses parent's cached snapshot without re-running formula.
    calls_gc = [0]

    class _StatefulSnapGrandchildR64(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_gc[0] += 1
                    val = 200_000.006 if calls_gc[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_gc_root = _batch4_sim(
        reform=_StatefulSnapGrandchildR64,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 102_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["az_p"]}},
            "households": {"h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        bool(sim_gc_root.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert calls_gc[0] == 1
    ch_cloned = sim_gc_root.get_branch("ch_cloned_r64", clone_system=True)
    assert (
        bool(ch_cloned.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert calls_gc[0] == 1
    ch_recomp = sim_gc_root.get_branch("ch_recomp_r64")
    ch_recomp.drop_computed_arrays()
    assert (
        bool(ch_recomp.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is False
    )
    assert calls_gc[0] == 2
    gch = ch_recomp.get_branch("gch_r64")
    assert (
        bool(gch.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]) is False
    )
    assert calls_gc[0] == 2
    del gch, ch_recomp, ch_cloned, sim_gc_root

    # R64 P2 #3: Cached None fallback on root preserves sparse June/July snapshots on child.
    class _NoneSnapR64(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_none = _batch4_sim(
        reform=_NoneSnapR64,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 200_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 180_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    assert list(sim_none.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    ch_none = sim_none.get_branch("ch_none_r64")
    assert list(ch_none.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    del ch_none, sim_none

    # R64 P2 #4: Child branch retains root's warmed exact64 behind delegating gross-earned reform.
    sim_fork = _batch4_sim(reform=_DelegateGrossEarnedR63, situation=cap_sit)
    _ = sim_fork.calculate("medicaid_ltss_gross_earned_income", PERIOD)
    ch_fork = sim_fork.get_branch("ch_fork_r64")
    assert list(
        ch_fork.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    del ch_fork, sim_fork

    # R64 P2 #5: Unchanged delegating gross-earned reform recovers exact cents above $131,072
    # ($131,072.03 wages - $95,288.03 Schedule C loss = exactly $2,982/mo -> True).
    cap_hi_sit = {
        "people": {
            k: {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "employment_income": {YEAR: 131_072.03},
                "self_employment_income": {YEAR: -95_288.03},
            }
            for k in ("az", "tn", "nm")
        },
        "marital_units": {
            "m1": {"members": ["az"]},
            "m2": {"members": ["tn"]},
            "m3": {"members": ["nm"]},
        },
        "households": {
            "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["tn"], "state_code": {YEAR: "TN"}},
            "h3": {"members": ["nm"], "state_code": {YEAR: "NM"}},
        },
    }
    for ref_opt in (None, _DelegateGrossEarnedR63):
        sim_hi = _batch4_sim(reform=ref_opt, situation=cap_hi_sit)
        assert list(
            sim_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [True, True, True]
        del sim_hi

    # R65 P2 #1: Direct blacklisted snapshot read with opt_out_cache=True reuses exact64 (1 call, [True, True]).
    calls_r65_1 = [0]

    class _SnapFlipR65(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_r65_1[0] += 1
                    val = 200_000.006 if calls_r65_1[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r65_1 = _batch4_sim(
        reform=_SnapFlipR65,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000.0
                    },
                },
                "tx_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_p"]},
                "m2": {"members": ["tx_p"]},
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx_p"], "state_code": {YEAR: "TX"}},
            },
        },
    )
    sim_r65_1.opt_out_cache = True
    sim_r65_1.tax_benefit_system.cache_blacklist = {
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
    }
    _ = sim_r65_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert list(
        sim_r65_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert calls_r65_1[0] == 1
    del sim_r65_1

    # R65 P2 #2: Parent drop+recompute after fork does NOT alter untouched child; direct Simulation.clone() retains exact64.
    calls_r65_2 = [0]

    class _SnapFlipR65_2(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_r65_2[0] += 1
                    val = 200_000.006 if calls_r65_2[0] == 1 else 199_999.994
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r65_2 = _batch4_sim(
        reform=_SnapFlipR65_2,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["az_p"]}},
            "households": {"h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    _ = sim_r65_2.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    ch_r65_2 = sim_r65_2.get_branch("ch_r65_2")
    cloned_r65_2 = sim_r65_2.clone(clone_tax_benefit_system=False)
    sim_r65_2.drop_computed_arrays()
    assert (
        bool(sim_r65_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is False
    )
    assert (
        bool(ch_r65_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert (
        bool(cloned_r65_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )
    assert calls_r65_2[0] == 2
    del cloned_r65_2, ch_r65_2, sim_r65_2

    # R65 P2 #3: Sparse target-month input + clearing CSRA + fork retains cached None fallback without rerunning formula.
    calls_r65_3 = [0]

    class _NoneThen160kR65(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    calls_r65_3[0] += 1
                    if calls_r65_3[0] == 1:
                        return None
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r65_3 = _batch4_sim(
        reform=_NoneThen160kR65,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 200_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 180_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    assert list(sim_r65_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    sim_r65_3.delete_arrays("medicaid_ltss_csra", PERIOD)
    ch_r65_3 = sim_r65_3.get_branch("ch_r65_3")
    assert list(ch_r65_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r65_3[0] == 1
    del ch_r65_3, sim_r65_3

    # R65 P2 #4: Parent wage edit after warming gross earnings and forking does NOT alter untouched child eligibility.
    sim_r65_4 = _batch4_sim(reform=_DelegateGrossEarnedR63, situation=cap_sit)
    _ = sim_r65_4.calculate("medicaid_ltss_gross_earned_income", PERIOD)
    ch_r65_4 = sim_r65_4.get_branch("ch_r65_4")
    sim_r65_4.set_input("employment_income", YEAR, [35_401.0, 35_401.0, 35_401.0])
    assert list(
        ch_r65_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    del ch_r65_4, sim_r65_4

    # R67 P2 #1: Core cache storage predicate matches holder.py (_do_not_store OR (opt_out_cache AND cache_blacklist)).
    for mode_label in ("blacklist_only", "opt_out_only", "do_not_store"):
        calls_r67_1 = [0]

        class _SnapUncachedR67(Reform):
            def apply(self):
                class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                    Variable
                ):
                    def formula(person, period, parameters):
                        calls_r67_1[0] += 1
                        if calls_r67_1[0] == 1:
                            return np.full(person.count, 200_000.006, dtype=np.float64)
                        return np.full(person.count, 199_999.994, dtype=np.float64)

                self.update_variable(
                    medicaid_ltss_couple_countable_resources_at_first_institutionalization
                )

        sim_r67_1 = _batch4_sim(
            reform=_SnapUncachedR67,
            situation={
                "people": {
                    "p1": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 100_000.003
                        },
                    },
                    "p2": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: True
                        },
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 99_999.0
                        },
                    },
                },
                "marital_units": {
                    "m1": {"members": ["p1"]},
                    "m2": {"members": ["p2"]},
                },
                "households": {
                    "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
                    "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
                },
            },
        )
        snap_nm = (
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization"
        )
        if mode_label == "blacklist_only":
            sim_r67_1.tax_benefit_system.cache_blacklist = [snap_nm]
            sim_r67_1.opt_out_cache = False
        elif mode_label == "opt_out_only":
            sim_r67_1.tax_benefit_system.cache_blacklist = []
            sim_r67_1.opt_out_cache = True
        else:
            sim_r67_1.get_holder(snap_nm)._do_not_store = True
        _ = sim_r67_1.calculate(snap_nm, PERIOD)
        elig_r67_1 = list(
            sim_r67_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
                bool
            )
        )
        if mode_label == "do_not_store":
            assert elig_r67_1 == [True, True]
            assert calls_r67_1[0] == 1
        else:
            # Core stores the float32 array when only one of opt_out_cache/cache_blacklist is set -> 1 call, exact64 preserved.
            assert elig_r67_1 == [True, True]
            assert calls_r67_1[0] == 1
        del sim_r67_1

    # R67 P2 #2 & #3: Sparse None fallback invalidated on child input edit + drop_computed_arrays(),
    # AND untouched fork with finite sparse snapshot reuses bound exact64 in 1 call.
    calls_r67_2 = [0]

    class _SparseNoneDropR67(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r67_2[0] += 1
                    emp = person("employment_income", period.this_year)
                    if np.any(emp > 0):
                        return np.full(person.count, 160_000.0, dtype=np.float64)
                    return None

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sparse_r67_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-06": 200_000.0
                },
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-07": 180_000.0
                },
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }
    sim_r67_2 = _batch4_sim(reform=_SparseNoneDropR67, situation=sparse_r67_sit)
    assert list(sim_r67_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    ch_r67_2 = sim_r67_2.get_branch("ch_r67_2")
    ch_r67_2.set_input("employment_income", YEAR, [100.0, 0.0])
    ch_r67_2.drop_computed_arrays()
    assert list(ch_r67_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert calls_r67_2[0] == 2
    del ch_r67_2, sim_r67_2

    calls_r67_3 = [0]

    class _SparseFiniteForkR67(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r67_3[0] += 1
                    if calls_r67_3[0] == 1:
                        return np.full(person.count, 200_000.0, dtype=np.float64)
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r67_3 = _batch4_sim(reform=_SparseFiniteForkR67, situation=sparse_r67_sit)
    assert list(sim_r67_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    sim_r67_3.delete_arrays("medicaid_ltss_csra", PERIOD)
    ch_r67_3 = sim_r67_3.get_branch("ch_r67_3")
    assert list(ch_r67_3.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r67_3[0] == 1
    del ch_r67_3, sim_r67_3

    # Round-68 P2 #1: selective branch invalidation (_drop_computed(since=...))
    # must preserve _ltss_bound_exact64 for finite computed snapshots whose Core
    # array survived Core's cutoff so a $200,000.006 snapshot stays [True, True]
    # without rerunning the formula or losing sub-cent float64 precision.
    calls_r68_1 = [0]

    class _PreciseSnapSelectiveDropR68(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r68_1[0] += 1
                    if calls_r68_1[0] == 1:
                        return np.full(person.count, 200_000.006, dtype=np.float64)
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    r68_prec_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_countable_resources": {PERIOD: 102_000.003},
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_countable_resources": {PERIOD: 90_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }
    sim_r68_1 = _batch4_sim(reform=_PreciseSnapSelectiveDropR68, situation=r68_prec_sit)
    sim_r68_1.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        PERIOD,
    )
    assert calls_r68_1[0] == 1
    # Warm an unrelated downstream variable AFTER the snapshot so Core's
    # selective _drop_computed(since=...) on the child branch retains the older
    # snapshot Core array while dropping later computed entries.
    sim_r68_1.calculate("adjusted_gross_income", YEAR)
    ch_r68_1 = sim_r68_1.get_branch("ch_r68_1")
    ch_r68_1.set_input("employment_income", YEAR, [100.0, 0.0])
    assert list(ch_r68_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        True,
        True,
    ]
    assert calls_r68_1[0] == 1
    del ch_r68_1, sim_r68_1

    # Round-68 P2 #2: explicit deletion of a snapshot period must evict
    # _ltss_probe_cache (and _ltss_bound_exact64) so clearing July's snapshot
    # and derived CSRA forces the formula to rerun instead of returning stale
    # [$100,000, $32,532].
    calls_r68_2 = [0]

    class _ExplicitDeleteProbeR68(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r68_2[0] += 1
                    if calls_r68_2[0] == 1:
                        return None
                    return np.full(person.count, 160_000.0, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r68_2 = _batch4_sim(reform=_ExplicitDeleteProbeR68, situation=sparse_r67_sit)
    assert list(sim_r68_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r68_2[0] == 1
    sim_r68_2.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
        PERIOD,
    )
    sim_r68_2.delete_arrays("medicaid_ltss_csra", PERIOD)
    assert list(sim_r68_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 80_000.0], abs=0.01
    )
    assert calls_r68_2[0] == 2
    del sim_r68_2

    # Round-69 P2: warming a sparse July snapshot on a child branch, editing an
    # unrelated input (adjusted_gross_income) read AFTER the probe, and clearing
    # the derived CSRA cache must preserve [$100,000, $90,000] in a single probe call.
    calls_r69 = [0]

    class _SparseChildUnrelatedEditR69(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r69[0] += 1
                    val = 200_000.0 if calls_r69[0] == 1 else 160_000.0
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r69 = _batch4_sim(reform=_SparseChildUnrelatedEditR69, situation=sparse_r67_sit)
    ch_r69 = sim_r69.get_branch("ch_r69")
    assert list(ch_r69.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r69[0] == 1
    ch_r69.calculate("adjusted_gross_income", YEAR)
    ch_r69.set_input("adjusted_gross_income", YEAR, [12_345.0])
    ch_r69.delete_arrays("medicaid_ltss_csra", PERIOD)
    assert list(ch_r69.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r69[0] == 1
    del ch_r69, sim_r69

    # Round-70 P2 #1: directly cloning a warmed child branch preserves valid July
    # sparse snapshot across an unrelated AGI edit on the clone in 1 call.
    calls_r70_1 = [0]

    class _SparseChildCloneR70(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r70_1[0] += 1
                    val = 200_000.006 if calls_r70_1[0] == 1 else 160_000.0
                    return np.full(person.count, val, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    r70_clone_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    PERIOD: "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-06": 1,
                    PERIOD: 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-06": True,
                    PERIOD: True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-06": True,
                    PERIOD: True,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-06": 200_000.0
                },
                "medicaid_ltss_countable_resources": {PERIOD: 102_000.003},
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    PERIOD: 180_000.0
                },
                "medicaid_ltss_countable_resources": {PERIOD: 92_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }
    sim_r70_1 = _batch4_sim(reform=_SparseChildCloneR70, situation=r70_clone_sit)
    ch_r70_1 = sim_r70_1.get_branch("ch_r70_1")
    assert list(ch_r70_1.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert calls_r70_1[0] == 1
    cl_r70_1 = ch_r70_1.clone(clone_tax_benefit_system=False)
    cl_r70_1.calculate("adjusted_gross_income", YEAR)
    cl_r70_1.set_input("adjusted_gross_income", YEAR, [12_345.0])
    cl_r70_1.delete_arrays("medicaid_ltss_csra", PERIOD)
    cl_r70_1.delete_arrays("medicaid_ltss_csra_resource_eligible", PERIOD)
    assert list(cl_r70_1.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 90_000.0], abs=0.01
    )
    assert list(
        cl_r70_1.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    assert calls_r70_1[0] == 1
    del cl_r70_1, ch_r70_1, sim_r70_1

    # Round-70 P2 #2: probe that mutates a branch input during call 1 does not
    # cache stale pre-edit result under post-edit sequence/generation.
    calls_r70_2 = [0]

    class _ProbeMutatesInputR70(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r70_2[0] += 1
                    emp = person("employment_income", period.this_year)
                    if calls_r70_2[0] == 1:
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.006)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r70_2 = _batch4_sim(reform=_ProbeMutatesInputR70, situation=r70_clone_sit)
    assert list(sim_r70_2.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert not bool(
        sim_r70_2.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    assert calls_r70_2[0] == 2
    del sim_r70_2

    # Round-72 P2 #2a: July probe that mutates employment_income and returns None
    # must retry against the edited input instead of caching June fallback ($100k).
    calls_r72_a = [0]

    class _ProbeMutatesThenNoneR72(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r72_a[0] += 1
                    emp = person("employment_income", period.this_year)
                    if calls_r72_a[0] == 1:
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                        return None
                    return np.where(emp > 0, 160_000.0, 200_000.006)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r72_a = _batch4_sim(reform=_ProbeMutatesThenNoneR72, situation=r70_clone_sit)
    assert list(sim_r72_a.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert not bool(
        sim_r72_a.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    assert calls_r72_a[0] == 2
    del sim_r72_a

    # Round-72 P2 #2b: root-first calculate of mutating snapshot must not publish
    # stale pre-edit finite result into _ltss_probe_cache under post-edit seq.
    calls_r72_b = [0]

    class _RootFirstMutateR72(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    calls_r72_b[0] += 1
                    emp = person("employment_income", period.this_year)
                    if calls_r72_b[0] == 1:
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.006)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r72_b = _batch4_sim(reform=_RootFirstMutateR72, situation=r70_clone_sit)
    # R73 P2 #1a: Root-first snapshot call WITHOUT delete_arrays must NOT return stale $100,000!
    sim_r72_b.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    assert list(sim_r72_b.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 90_000.0], abs=0.01
    )
    assert calls_r72_b[0] == 2
    del sim_r72_b

    # R73 P2 #1b: Retry that flips a reformed defined_for mask must recompute df_mask on both root and branch.
    calls_r73_df = [0]

    class _FlipDefinedForR73(Reform):
        def apply(self):
            class r73_snap_df(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R73 dynamic defined_for"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) == 0

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r73_snap_df"

                def formula(person, period, parameters):
                    calls_r73_df[0] += 1
                    emp = person("employment_income", period.this_year)
                    if np.all(emp == np.array([0.0, 100.0])):
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp == 0, 160_000.0, 180_000.0)

            if "r73_snap_df" not in self.variables:
                self.add_variable(r73_snap_df)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    from copy import deepcopy

    r73_df_sit = deepcopy(r70_clone_sit)
    r73_df_sit["people"]["p1"]["employment_income"] = {YEAR: 0.0}
    r73_df_sit["people"]["p2"]["employment_income"] = {YEAR: 100.0}
    r73_df_sit["people"]["p2"].pop(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", None
    )
    r73_df_sit["people"]["p1"].pop(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", None
    )
    sim_r73_df_root = _batch4_sim(reform=_FlipDefinedForR73, situation=r73_df_sit)
    assert list(
        sim_r73_df_root.calculate("medicaid_ltss_csra", PERIOD)
    ) == pytest.approx([32_532, 80_000.0], abs=0.01)
    sim_r73_df_br_base = _batch4_sim(reform=_FlipDefinedForR73, situation=r73_df_sit)
    br_r73_df = sim_r73_df_br_base.get_branch("r73_df")
    assert list(br_r73_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532, 80_000.0], abs=0.01
    )
    del sim_r73_df_root, sim_r73_df_br_base, br_r73_df


def test_batch4_round74_regressions():
    """Round-74 Core mutation/cache/branch/clone & None-returning reform regressions."""
    from copy import deepcopy
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us import Simulation
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"
    base_sit = {
        "people": {
            "p1": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "employment_income": {YEAR: 0.0},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
            "p2": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "employment_income": {YEAR: 100.0},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
            "p3_masked": {
                "age": {YEAR: 60},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "employment_income": {YEAR: 0.0},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
            },
        },
        "marital_units": {
            "m1": {"members": ["p1"]},
            "m2": {"members": ["p2"]},
            "m3": {"members": ["p3_masked"]},
        },
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
            "h3": {"members": ["p3_masked"], "state_code": {YEAR: "AZ"}},
        },
    }

    # P2 #1: Root-first mutating snapshot (including Core defined_for masking
    # on row 2) must NOT survive fork, clone, or unrelated root input write.
    class _MutSnapR74(Reform):
        def apply(self):
            class r74_mask_gate(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R74 mask gate"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 75

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r74_mask_gate"

                def formula(person, period, parameters):
                    emp = person("employment_income", period.this_year)
                    if np.all(emp[:2] == np.array([0.0, 100.0])):
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.0)

            if "r74_mask_gate" not in self.variables:
                self.add_variable(r74_mask_gate)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_mut = _batch4_sim(reform=_MutSnapR74, situation=deepcopy(base_sit))
    sim_mut.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    # (1a) Fork immediately after mutating root snapshot -> [$80k, $100k, floor]
    ch_mut = sim_mut.get_branch("ch_mut")
    assert list(ch_mut.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 100_000.0, 32_532], abs=0.01
    )
    # (1b) Clone immediately after mutating root snapshot -> [$80k, $100k, floor]
    cl_mut = sim_mut.clone(clone_tax_benefit_system=False)
    assert list(cl_mut.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 100_000.0, 32_532], abs=0.01
    )
    # (1c) Unrelated root input write before CSRA -> [$80k, $100k, floor]
    sim_mut.set_input("adjusted_gross_income", YEAR, [1_000.0])
    assert list(sim_mut.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [80_000.0, 100_000.0, 32_532], abs=0.01
    )
    del ch_mut, cl_mut, sim_mut

    # P2 #2: Snapshot retry must invalidate computed intermediate dependencies of defined_for.
    two_p_sit = {
        "people": {k: deepcopy(base_sit["people"][k]) for k in ("p1", "p2")},
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["p2"], "state_code": {YEAR: "AZ"}},
        },
    }

    class _IntermDfMutSnapR74(Reform):
        def apply(self):
            class r74_emp_zero(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R74 computed intermediate"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) == 0

            class r74_snap_df_interm(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R74 defined_for using computed intermediate"

                def formula(person, period, parameters):
                    return person("r74_emp_zero", period)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r74_snap_df_interm"

                def formula(person, period, parameters):
                    emp = person("employment_income", period.this_year)
                    if np.all(emp == np.array([0.0, 100.0])):
                        person.simulation.set_input(
                            "employment_income", period.this_year, [100.0, 0.0]
                        )
                    return np.where(emp > 0, 160_000.0, 200_000.0)

            for v_cls in (r74_emp_zero, r74_snap_df_interm):
                if v_cls.__name__ not in self.variables:
                    self.add_variable(v_cls)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_df_root = _batch4_sim(reform=_IntermDfMutSnapR74, situation=deepcopy(two_p_sit))
    assert list(sim_df_root.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532, 100_000.0], abs=0.01
    )
    sim_df_br = _batch4_sim(reform=_IntermDfMutSnapR74, situation=deepcopy(two_p_sit))
    br_df = sim_df_br.get_branch("br_df")
    assert list(br_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532, 100_000.0], abs=0.01
    )
    del sim_df_root, br_df, sim_df_br

    # Round-75 P2 #1: Root-first mutating snapshot + intermediate defined_for mask
    # across root, fork, clone, and snapshot reading the cached intermediate itself.
    sim_df_r75_root = _batch4_sim(
        reform=_IntermDfMutSnapR74, situation=deepcopy(two_p_sit)
    )
    sim_df_r75_root.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    br_r75 = sim_df_r75_root.get_branch("br_r75")
    assert list(br_r75.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532, 100_000.0], abs=0.01
    )
    cl_r75 = sim_df_r75_root.clone(clone_tax_benefit_system=False)
    assert list(cl_r75.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532, 100_000.0], abs=0.01
    )
    assert list(
        sim_df_r75_root.calculate("medicaid_ltss_csra", PERIOD)
    ) == pytest.approx([32_532, 100_000.0], abs=0.01)
    del sim_df_r75_root, br_r75, cl_r75

    class _SnapReadsIntermR75(Reform):
        def apply(self):
            class _r75_interm_val(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R75 intermediate value"
                default_value = 0.0

                def formula(person, period, parameters):
                    return np.where(
                        person("age", period.this_year) >= 75, 160_000.0, 200_000.0
                    )

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "_r75_interm_val"

                def formula(person, period, parameters):
                    val = person("_r75_interm_val", period)
                    age_arr = person("age", period.this_year)
                    if age_arr[0] == 75:
                        person.simulation.set_input("age", period.this_year, [70, 70])
                    return np.where(val >= 190_000.0, 200_000.0, 160_000.0)

            if "_r75_interm_val" not in self.variables:
                self.add_variable(_r75_interm_val)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r75_int = _batch4_sim(reform=_SnapReadsIntermR75, situation=deepcopy(two_p_sit))
    sim_r75_int.calculate("_r75_interm_val", PERIOD)
    assert list(sim_r75_int.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [100_000.0, 100_000.0], abs=0.01
    )
    del sim_r75_int

    # Round-75 P2 #2: Evicting derived annual total must NOT delete explicit monthly inputs.
    two_p_mo_sit = deepcopy(two_p_sit)
    two_p_mo_sit["people"]["p1"]["medicaid_ltss_reported_gross_unearned_income"] = {
        f"2026-{m:02d}": 100.0 * m for m in range(1, 13)
    }
    sim_r75_keep = _batch4_sim(reform=_IntermDfMutSnapR74, situation=two_p_mo_sit)
    sim_r75_keep.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)
    sim_r75_keep.calculate("medicaid_ltss_csra", PERIOD)
    rep_h_r75 = sim_r75_keep.get_holder("medicaid_ltss_reported_gross_unearned_income")
    kept_mo = [
        p
        for p in rep_h_r75.get_input_periods(branch_name="default")
        if p.unit == "month" and p.start.year == 2026
    ]
    assert len(kept_mo) == 12
    assert float(rep_h_r75.get_array("2026-07", branch_name="default")[0]) == 700.0
    del sim_r75_keep

    # P2 #4 & Round-75 P2 #3: July reform returning None on hospital flag or QIT deposit
    # must NOT carry June inputs into July, including standalone June-only QIT array
    # execution and after in-memory derived-cache restore (cleared _ltss_formula_none_state).
    class _NoneQitHospReformR74(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                def formula(person, period, parameters):
                    return None

            class medicaid_ltss_unearned_income_deposited_to_qit(Variable):
                def formula(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_unearned_income_deposited_to_qit)

    sim_none_qit = _batch4_sim(
        reform=_NoneQitHospReformR74,
        situation={
            "people": {
                "az_jun_qit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                },
                "tn_jun_qit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_needs_based_income": {PERIOD: 500.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                    "medicaid_ltss_needs_based_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                },
                "nm_jun_qit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["az_jun_qit"]},
                "m2": {"members": ["tn_jun_qit"]},
                "m3": {"members": ["nm_jun_qit"]},
            },
            "households": {
                "h1": {"members": ["az_jun_qit"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tn_jun_qit"], "state_code": {YEAR: "TN"}},
                "h3": {"members": ["nm_jun_qit"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(
        sim_none_qit.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([3_100.0, 3_100.0, 3_100.0], abs=0.01)
    assert list(
        sim_none_qit.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    # Replay derived-cache restore: wipe _ltss_formula_none_state & derived outputs while
    # keeping QIT's restored July derived array -> must STILL return [3100, 3100, 3100] / False.
    qit_h_r75 = sim_none_qit.get_holder(
        "medicaid_ltss_unearned_income_deposited_to_qit"
    )
    if hasattr(qit_h_r75, "_ltss_formula_none_state"):
        qit_h_r75._ltss_formula_none_state.clear()
    for vn_clr in (
        "medicaid_ltss_individual_countable_income",
        "is_medicaid_ltss_income_eligible",
    ):
        sim_none_qit.get_holder(vn_clr).delete_arrays(PERIOD, branch_name="default")
    sim_none_qit._fast_cache.clear()
    assert list(
        sim_none_qit.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([3_100.0, 3_100.0, 3_100.0], abs=0.01)
    assert list(
        sim_none_qit.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, False]
    del sim_none_qit

    # Round-75 P2 #4: Layered reforms (adds + later formula returning None) must not carry June interest.
    class _AddsIntR75(Reform):
        def apply(self):
            class medicaid_ltss_reported_interest_income(Variable):
                adds = ["interest_income"]

            self.update_variable(medicaid_ltss_reported_interest_income)

    class _NoneIntR75(Reform):
        def apply(self):
            class medicaid_ltss_reported_interest_income(Variable):
                def formula(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_reported_interest_income)

    sim_lay_int = _batch4_sim(
        reform=(_AddsIntR75, _NoneIntR75),
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_interest_income": {"2026-06": 200.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert list(
        sim_lay_int.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0], abs=0.01)
    del sim_lay_int

    # Round-75 P2 #5: Explicit monthly_age: 0 (omitting age -> default 40) must NOT be overwritten,
    # while sparse peer omitting monthly_age with explicit age: 75 still uses 75.
    sim_age0_r75 = _batch4_sim(
        situation={
            "people": {
                "in_infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_deemable_parent_in_admission_month": {
                        PERIOD: True
                    },
                },
                "az_infant_imd": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "az_elder_sparse": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["in_infant"]},
                "m2": {"members": ["az_infant_imd"]},
                "m3": {"members": ["az_elder_sparse"]},
            },
            "households": {
                "h1": {"members": ["in_infant"], "state_code": {YEAR: "IN"}},
                "h2": {
                    "members": ["az_infant_imd", "az_elder_sparse"],
                    "state_code": {YEAR: "AZ"},
                },
            },
        }
    )
    assert list(
        sim_age0_r75.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_age0_r75

    # --- Round-76 regressions (all 5 runtime P2s from R75) ---
    # P2 #1: Stale defined_for mask moving from row 0 to row 1 when only row 1
    # qualifies for CSRA must still evict derived caches across root, fork, clone.
    class _MutSnapShiftMaskR76(Reform):
        def apply(self):
            class r76_mask_var(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False
                label = "R76 shifting defined_for mask"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) > 50_000

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r76_mask_var"

                def formula(person, period, parameters):
                    sim_m = person.simulation
                    emp = person("employment_income", period.this_year)
                    if float(emp[0]) > 50_000 and float(emp[1]) <= 50_000:
                        sim_m.set_input(
                            "employment_income",
                            period.this_year,
                            np.array([0.0, 100_000.0], dtype=np.float32),
                        )
                    return np.array([160_000.0, 200_000.0], dtype=np.float32)

            if "r76_mask_var" not in self.variables:
                self.add_variable(r76_mask_var)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r76_mask = _batch4_sim(
        reform=_MutSnapShiftMaskR76,
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 100_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 0.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {
                "m0": {"members": ["p0"]},
                "m1": {"members": ["p1"]},
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    # Warm root snapshot first (leaves stale defined_for mask [True, False] cached).
    sim_r76_mask.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    cl_r76_mask = sim_r76_mask.clone(clone_tax_benefit_system=False)
    br_r76_mask = sim_r76_mask.get_branch("br_r76")
    for _s_m in (sim_r76_mask, cl_r76_mask, br_r76_mask):
        assert list(_s_m.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
            [0.0, 100_000.0], abs=0.02
        )
    del sim_r76_mask, cl_r76_mask, br_r76_mask

    # P2 #2 & #5: Forked branch with warmed annual total + mutating July CSRA
    # preserves BOTH the branch's explicit July $999 override AND explicit monthly_age: 0.
    class _MutSnapKeepAllR76(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    sim_k = person.simulation
                    if float(person("employment_income", period.this_year)[0]) == 0.0:
                        sim_k.set_input(
                            "employment_income",
                            period.this_year,
                            np.full(person.count, 10.0, dtype=np.float32),
                        )
                    return np.full(person.count, 200_000.0, dtype=np.float32)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    sim_r76_br = _batch4_sim(
        reform=_MutSnapKeepAllR76,
        situation={
            "people": {
                "in_infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 700.0 for m in range(1, 13)
                    },
                    "medicaid_ltss_has_deemable_parent_in_admission_month": {
                        PERIOD: True
                    },
                },
                "az_infant_imd": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "az_elder": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["in_infant"]},
                "m2": {"members": ["az_infant_imd"]},
                "m3": {"members": ["az_elder"]},
            },
            "households": {
                "h1": {"members": ["in_infant"], "state_code": {YEAR: "IN"}},
                "h2": {
                    "members": ["az_infant_imd", "az_elder"],
                    "state_code": {YEAR: "AZ"},
                },
            },
        },
    )
    br_r76 = sim_r76_br.get_branch("br_ov")
    br_r76.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        np.array([999.0, -1.0, -1.0], dtype=np.float32),
    )
    # Warm annual totals on both variables before mutating July CSRA.
    br_r76.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)
    br_r76.calculate("monthly_age", YEAR)
    br_r76.calculate("medicaid_ltss_csra", PERIOD)
    assert float(
        br_r76.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(999.0, abs=0.01)
    assert list(
        br_r76.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r76_br, br_r76

    # P2 #3: None-recovery probe must honor Core's defined_for gate and NEVER
    # execute a mutating QIT formula when every row is masked out.
    class _MaskedMutQitR76(Reform):
        def apply(self):
            class r76_qit_never(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False
                label = "R76 always-false defined_for"

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class medicaid_ltss_unearned_income_deposited_to_qit(Variable):
                defined_for = "r76_qit_never"

                def formula(person, period, parameters):
                    person.simulation.set_input(
                        "employment_income",
                        period.this_year,
                        np.full(person.count, 99_200.0, dtype=np.float32),
                    )
                    return None

            if "r76_qit_never" not in self.variables:
                self.add_variable(r76_qit_never)
            self.update_variable(medicaid_ltss_unearned_income_deposited_to_qit)

    sim_r76_df = _batch4_sim(
        reform=_MaskedMutQitR76,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        "2026-06": 200.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}}},
        },
    )
    sim_r76_df.calculate("medicaid_ltss_unearned_income_deposited_to_qit", PERIOD)
    q_h_df = sim_r76_df.get_holder("medicaid_ltss_unearned_income_deposited_to_qit")
    if hasattr(q_h_df, "_ltss_formula_none_state"):
        q_h_df._ltss_formula_none_state.clear()
    assert float(
        sim_r76_df.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0, abs=0.01)
    assert float(sim_r76_df.calculate("employment_income", YEAR)[0]) == pytest.approx(
        0.0, abs=0.01
    )
    del sim_r76_df

    # P2 #4: Layered adds + July None formula on PUBLIC medicaid_ltss_interest_income
    # must return $0 (not carry June's $200) and leave AZ countable income at $3,000.
    class _AddsPubIntR76(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                adds = ["interest_income"]

            self.update_variable(medicaid_ltss_interest_income)

    class _NonePubIntR76(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)

    sim_r76_pub_int = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76),
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_r76_pub_int.calculate("medicaid_ltss_interest_income", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert float(
        sim_r76_pub_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[
            0
        ]
    ) == pytest.approx(3_000.0, abs=0.01)
    del sim_r76_pub_int

    # Round-77 regressions (all 6 runtime P2s from Round 76; P2 #7 is in YAML):
    # P2 #1 & #5: Layered adds under active mutating snapshot formula with
    # defined_for resolves [0, 100k] on fork/root/clone AND child CSRA NEVER
    # evicts unrelated parent June caches.
    _calls_june_r77 = {"n": 0}

    class _SnapAddsR77(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                adds = ["medicaid_ltss_individual_countable_resources"]

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    class _LayeredMutSnapR77(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH
            from policyengine_us.entities import Person

            class r77_mask_var(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R77 mask"

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) > 50_000

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                defined_for = "r77_mask_var"

                def formula(person, period, parameters):
                    sim_k = person.simulation
                    emp = person("employment_income", period.this_year)
                    if float(emp[0]) > 50_000 and float(emp[1]) <= 50_000:
                        sim_k.set_input(
                            "employment_income",
                            period.this_year,
                            np.array([0.0, 100_000.0], dtype=np.float32),
                        )
                    return np.array([160_000.0, 200_000.0], dtype=np.float32)

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    if str(period) == "2026-06":
                        _calls_june_r77["n"] += 1
                    return np.full(person.count, 123.0, dtype=np.float32)

            if "r77_mask_var" not in self.variables:
                self.add_variable(r77_mask_var)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )
            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_r77_mask = _batch4_sim(
        reform=(_SnapAddsR77, _LayeredMutSnapR77),
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 100_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 0.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    sim_r77_mask.calculate("medicaid_ltss_qit_adjusted_unearned_income", "2026-06")
    assert _calls_june_r77["n"] == 1
    sim_r77_mask.calculate(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization", PERIOD
    )
    br_r77 = sim_r77_mask.get_branch("br_r77")
    cl_r77 = sim_r77_mask.clone(clone_tax_benefit_system=False)
    assert list(br_r77.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.02
    )
    sim_r77_mask.calculate("medicaid_ltss_qit_adjusted_unearned_income", "2026-06")
    assert _calls_june_r77["n"] == 1
    assert list(sim_r77_mask.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.02
    )
    assert list(cl_r77.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.02
    )
    del sim_r77_mask, br_r77, cl_r77

    # P2 #2 & #3: Mixed AZ/TN/NM + CO with layered adds + July None public interest
    # returns [0, 0, 0, 200], and AZ countable income with direct July gross unearned
    # $3,000 + annual interest $2,400 is $3,000 both cold and after warming interest.
    sim_r77_mix = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76),
        situation={
            "people": {
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_000.0},
                },
                "tn": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                },
                "nm": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                },
                "co": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_interest_income": {"2026-06": 200.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["az"]},
                "m1": {"members": ["tn"]},
                "m2": {"members": ["nm"]},
                "m3": {"members": ["co"]},
            },
            "households": {
                "h0": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["tn"], "state_code": {YEAR: "TN"}},
                "h2": {"members": ["nm"], "state_code": {YEAR: "NM"}},
                "h3": {"members": ["co"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_r77_mix.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0, 0.0, 0.0, 200.0], abs=0.01)
    assert float(
        sim_r77_mix.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    _sit_r77_ord = {
        "people": {
            "az": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_gross_unearned_income": {PERIOD: 3_000.0},
                "interest_income": {YEAR: 2_400.0},
            }
        },
        "marital_units": {"m0": {"members": ["az"]}},
        "households": {"h0": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
    }
    sim_r77_cold = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76), situation=_sit_r77_ord
    )
    sim_r77_warm = _batch4_sim(
        reform=(_AddsPubIntR76, _NonePubIntR76), situation=_sit_r77_ord
    )
    sim_r77_warm.calculate("medicaid_ltss_interest_income", PERIOD)
    assert float(
        sim_r77_cold.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert float(
        sim_r77_warm.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    del sim_r77_mix, sim_r77_cold, sim_r77_warm

    # P2 #4: Layered adds + July None on hospital, reported gross unearned, and
    # reported gross earned must NOT carry June inputs into July.
    class _SelAddsR77(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                adds = ["is_ssi_aged_blind_disabled"]

            class medicaid_ltss_reported_gross_unearned_income(Variable):
                adds = ["interest_income"]

            class medicaid_ltss_reported_gross_earned_income(Variable):
                adds = ["employment_income"]

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_reported_gross_unearned_income)
            self.update_variable(medicaid_ltss_reported_gross_earned_income)

    class _SelNoneR77(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            class medicaid_ltss_reported_gross_unearned_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            class medicaid_ltss_reported_gross_earned_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_reported_gross_unearned_income)
            self.update_variable(medicaid_ltss_reported_gross_earned_income)

    sim_r77_sel = _batch4_sim(
        reform=(_SelAddsR77, _SelNoneR77),
        situation={
            "people": {
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 2_000.0
                    },
                    "medicaid_ltss_reported_gross_earned_income": {"2026-06": 700.0},
                    "social_security_retirement": {YEAR: 36_000.0},
                    "employment_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m0": {"members": ["az"]}},
            "households": {"h0": {"members": ["az"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        str(
            sim_r77_sel.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "SPECIAL_INCOME"
    )
    assert float(
        sim_r77_sel.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert float(
        sim_r77_sel.calculate("medicaid_ltss_gross_earned_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    del sim_r77_sel

    # P2 #6: dump_simulation + restore_simulation preserves explicit infant monthly_age: 0.
    import tempfile

    from policyengine_core.tools.simulation_dumper import (
        dump_simulation as _dump_r77,
        restore_simulation as _restore_r77,
    )

    sim_r77_dr = _batch4_sim(
        situation={
            "people": {
                "in_infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_deemable_parent_in_admission_month": {
                        PERIOD: True
                    },
                },
                "az_infant_imd": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "az_elder": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "marital_units": {
                "m0": {"members": ["in_infant"]},
                "m1": {"members": ["az_infant_imd"]},
                "m2": {"members": ["az_elder"]},
            },
            "households": {
                "h0": {"members": ["in_infant"], "state_code": {YEAR: "IN"}},
                "h1": {"members": ["az_infant_imd"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["az_elder"], "state_code": {YEAR: "AZ"}},
            },
        }
    )
    with tempfile.TemporaryDirectory() as _tmp_r77:
        _dump_r77(sim_r77_dr, _tmp_r77)
        _rest_r77 = _restore_r77(_tmp_r77, sim_r77_dr.tax_benefit_system)
        assert list(
            _rest_r77.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r77_dr, _rest_r77

    # Round-78 regressions (P2 #1 child CSRA retry on detached clone, P2 #2 mixed-state
    # calculate_output_add + uprating, P2 #3 empty adds=[], P2 #4 unwrapped native Core
    # dump_simulation/restore_simulation without sidecar):
    from policyengine_core.model_api import calculate_output_add as _calc_out_add_r78

    class _ChildMutSnapR78(Reform):
        def apply(self):
            class _r78_src(Variable):
                value_type = float
                entity = Person
                label = "R78 source"
                definition_period = MONTH
                default_value = 0.0

            class _r78_derived(Variable):
                value_type = float
                entity = Person
                label = "R78 derived"
                definition_period = MONTH

                def formula(person, period, parameters):
                    return person("_r78_src", period)

            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                def formula(person, period, parameters):
                    d = person("_r78_derived", period)
                    sim = person.simulation
                    h = sim.get_holder("_r78_src")
                    cur = h.get_array(period, branch_name=sim.branch_name)
                    if cur is None or float(cur[1]) == 0.0:
                        sim.set_input(
                            "_r78_src",
                            period,
                            np.array([0.0, 200_000.0], dtype=np.float32),
                        )
                    return d

            if "_r78_src" not in self.variables:
                self.add_variable(_r78_src)
            if "_r78_derived" not in self.variables:
                self.add_variable(_r78_derived)
            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    root_r78 = _batch4_sim(
        reform=_ChildMutSnapR78,
        situation={
            "people": {
                "p0": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: False},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                },
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "AZ"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    _ = root_r78.calculate("_r78_derived", PERIOD)
    ch_r78 = root_r78.get_branch("ch_r78")
    assert list(ch_r78.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 100_000.0], abs=0.05
    )
    del root_r78, ch_r78

    class _CalcAddIntR78(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                calculate_output = _calc_out_add_r78

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)

    class _UprIntR78(Reform):
        def apply(self):
            self.parameters.gov.bls.cpi.cpi_u.update(start="2026-06-01", value=100.0)
            self.parameters.gov.bls.cpi.cpi_u.update(start="2026-07-01", value=200.0)

            class medicaid_ltss_interest_income(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)
            self.variables[
                "medicaid_ltss_interest_income"
            ]._uprating = "gov.bls.cpi.cpi_u"

    sit_r78_int = {
        "people": {
            "a": {"medicaid_ltss_interest_income": {"2026-06": 200.0}},
            "b": {"medicaid_ltss_interest_income": {"2026-06": 200.0}},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
        },
    }
    sim_r78_ca = _batch4_sim(reform=_CalcAddIntR78, situation=sit_r78_int)
    assert list(
        sim_r78_ca.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0, 0.0])
    sim_r78_up = _batch4_sim(reform=_UprIntR78, situation=sit_r78_int)
    assert list(
        sim_r78_up.calculate("medicaid_ltss_interest_income", PERIOD)
    ) == pytest.approx([0.0, 400.0])
    del sim_r78_ca, sim_r78_up

    class _EmptyAddsR78(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                adds = []

            class medicaid_ltss_reported_gross_unearned_income(Variable):
                adds = []

            self.update_variable(medicaid_ltss_is_hospital_inpatient)
            self.update_variable(medicaid_ltss_reported_gross_unearned_income)

    sim_r78_ea = _batch4_sim(
        reform=_EmptyAddsR78,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 2_000.0
                    },
                    "social_security": {YEAR: 36_000.0},
                }
            },
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        str(
            sim_r78_ea.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "SPECIAL_INCOME"
    )
    assert float(
        sim_r78_ea.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.05)
    del sim_r78_ea

    sim_r78_dr = _batch4_sim(
        situation={
            "people": {
                "infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
                "adult40": {
                    "age": {YEAR: 40},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: True},
                    "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                        PERIOD: True
                    },
                },
            },
            "households": {
                "h1": {"members": ["infant"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["adult40"], "state_code": {YEAR: "AZ"}},
            },
        }
    )
    _raw_dump_r78 = getattr(_dump_r77, "__wrapped__", _dump_r77)
    _raw_restore_r78 = getattr(_restore_r77, "__wrapped__", _restore_r77)
    with tempfile.TemporaryDirectory() as _tmp_r78:
        _raw_dump_r78(sim_r78_dr, _tmp_r78)
        _rest_r78 = _raw_restore_r78(_tmp_r78, sim_r78_dr.tax_benefit_system)
        assert list(
            _rest_r78.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()
        ) == ["SPECIAL_INCOME", "UNMODELED"]
    del sim_r78_dr, _rest_r78
    gc.collect()


def test_batch4_round79_regressions():
    """Guard all Batch 4 Round-78 P2 fixes (nested ancestor branch CSRA retry,
    zero starting uprating index AZ/CO fallback, warm-branch cross-period
    dependency recording on mixed-state interest/dividend fallback, sparse
    AZ pre-1989 flag isolation, and AZ pre-1989 skipping raising snapshot)."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, Person, Variable

    # 1 (P2 #1). Nested ancestor branch ("mid") with derived cache in CSRA retry.
    class _MutSnapMidR79(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    sim = person.simulation
                    _ = person("medicaid_ltss_countable_resources", period)
                    if getattr(sim, "branch_name", "default") == "leaf" and not getattr(
                        sim, "_did_mut_r79", False
                    ):
                        sim._did_mut_r79 = True
                        sim.set_input(
                            "medicaid_ltss_countable_resources",
                            period,
                            np.array([200_000.0, 200_000.0], dtype=np.float32),
                        )
                    return person("medicaid_ltss_countable_resources", period)

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    s1 = _batch4_sim(
        reform=_MutSnapMidR79,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 40_000},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 40_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    mid = s1.get_branch("mid")
    mid.get_holder("medicaid_ltss_countable_resources").put_in_cache(
        np.array([40_000.0, 40_000.0], dtype=np.float32),
        PERIOD,
        branch_name="mid",
        derived=True,
    )
    leaf = mid.get_branch("leaf")
    assert float(leaf.calculate("medicaid_ltss_csra", PERIOD)[1]) == pytest.approx(
        100_000.0, abs=0.5
    )

    # 2 & 3 (P2 #2 & #3). Zero starting index AZ/CO fallback + warm-branch invalidation.
    class _ZeroIdxAndWarmR79(Reform):
        def apply(self):
            class medicaid_ltss_interest_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula_2026_07(person, period, parameters):
                    return None

            class medicaid_ltss_dividend_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula_2026_07(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_interest_income)
            self.update_variable(medicaid_ltss_dividend_income)

            def _add_index(params):
                # A zero CPI-U would also force unrelated policy amounts to
                # grow from a zero index before the LTSS fallback runs.
                params.gov.add_child(
                    "r79_idx",
                    Parameter(
                        "gov.r79_idx",
                        data={
                            "values": {
                                "2026-06-01": 0.0,
                                "2026-07-01": 1.0,
                                "2026-08-01": 2.0,
                            }
                        },
                    ),
                )
                return params

            self.modify_parameters(_add_index)

    s2 = _batch4_sim(
        reform=_ZeroIdxAndWarmR79,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 200},
                    "medicaid_ltss_dividend_income": {"2026-06": 250},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 200},
                    "medicaid_ltss_dividend_income": {"2026-06": 250},
                },
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    s2.tax_benefit_system.variables[
        "medicaid_ltss_interest_income"
    ]._uprating = "gov.r79_idx"
    s2.tax_benefit_system.variables[
        "medicaid_ltss_dividend_income"
    ]._uprating = "gov.r79_idx"
    assert s2.calculate("medicaid_ltss_interest_income", "2026-07").tolist() == [
        0.0,
        200.0,
    ]
    assert s2.calculate("medicaid_ltss_dividend_income", "2026-07").tolist() == [
        0.0,
        250.0,
    ]

    s3 = _batch4_sim(
        reform=_ZeroIdxAndWarmR79,
        situation={
            "people": {
                "az_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 400},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_interest_income": {"2026-06": 400},
                },
            },
            "households": {
                "h1": {"members": ["az_p"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    s3.tax_benefit_system.variables[
        "medicaid_ltss_interest_income"
    ]._uprating = "gov.r79_idx"
    warm = s3.get_branch("warm")
    cold = s3.get_branch("cold")
    _ = warm.calculate("medicaid_ltss_interest_income", "2026-08")
    warm.set_input(
        "medicaid_ltss_interest_income",
        "2026-07",
        np.array([1234.0, 1234.0], dtype=np.float32),
    )
    cold.set_input(
        "medicaid_ltss_interest_income",
        "2026-07",
        np.array([1234.0, 1234.0], dtype=np.float32),
    )
    np.testing.assert_allclose(
        warm.calculate("medicaid_ltss_interest_income", "2026-08"),
        cold.calculate("medicaid_ltss_interest_income", "2026-08"),
    )

    # 4 (R79 P2 #4 & R80 P2 #1). Unrelated household Feb False flag never flips
    # AZ pre-1989 applicant in Feb, in Mar (carried without new March flag), under
    # a 2-point age axis (Core tiling), or via plain SimulationBuilder.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    s4_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-02": "INSTITUTIONAL",
                    "2026-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-02": 1,
                    "2026-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-02": True,
                    "2026-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-02": False,
                    "2026-03": False,
                },
                "az_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                    "2026-01": True
                },
                "medicaid_ltss_individual_countable_resources": {
                    "2026-02": 10_000,
                    "2026-03": 10_000,
                },
                "medicaid_ltss_csra_resources_awaiting_transfer": {
                    "2026-02": 8_000,
                    "2026-03": 8_000,
                },
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-02": "INSTITUTIONAL",
                    "2026-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-02": 1,
                    "2026-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-02": True,
                    "2026-03": True,
                },
                "az_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                    "2026-02": False
                },
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "AZ"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "AZ"}},
        },
    }
    s4 = Simulation(situation=s4_sit)
    for mp4 in ("2026-02", "2026-03"):
        assert float(s4.calculate("medicaid_ltss_csra", mp4)[0]) == 0.0
        assert not bool(s4.calculate("medicaid_ltss_csra_resource_eligible", mp4)[0])
    s4_ax = Simulation(
        situation=dict(
            s4_sit,
            axes=[[{"name": "age", "period": YEAR, "min": 75, "max": 76, "count": 2}]],
        )
    )
    assert list(s4_ax.calculate("medicaid_ltss_csra", "2026-02")[::2]) == [0.0, 0.0]
    assert list(
        s4_ax.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[::2]
    ) == [False, False]
    import copy as _copy_r80

    s4_sb_dict = _copy_r80.deepcopy(s4_sit)
    s4_sb = SimulationBuilder().build_from_dict(system, s4_sb_dict)
    # R81 P2 #1c: Editing caller's dict after build must not change a cold March read.
    s4_sb_dict["people"]["a"]["az_medicaid_ltss_pre_sept_30_1989_institutionalization"][
        "2026-03"
    ] = False
    assert float(s4_sb.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_sb.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    assert float(s4_sb.calculate("medicaid_ltss_csra", "2026-03")[0]) == 0.0
    assert not bool(
        s4_sb.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    # R81 P2 #1a: Post-build March set_input(False) overrides carried January True -> $32,532 / True.
    s4_sb.set_input(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
        "2026-03",
        [False, False],
    )
    assert float(s4_sb.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        32_532, abs=0.01
    )
    assert bool(s4_sb.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    # R81 P2 #1b: Explicit None in February for applicant must NOT erase carried January True.
    s4_null_sit = _copy_r80.deepcopy(s4_sit)
    s4_null_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ]["2026-02"] = None
    s4_null = Simulation(situation=s4_null_sit)
    assert float(s4_null.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_null.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )

    # 5 (P2 #5). AZ pre-1989 applicant skips unavailable reformed snapshot.
    class _BoomSnapR79(Reform):
        def apply(self):
            class medicaid_ltss_couple_countable_resources_at_first_institutionalization(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    raise RuntimeError("snapshot unavailable")

            self.update_variable(
                medicaid_ltss_couple_countable_resources_at_first_institutionalization
            )

    s5 = _batch4_sim(
        reform=_BoomSnapR79,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "az_medicaid_ltss_pre_sept_30_1989_institutionalization": {
                        PERIOD: True
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(s5.calculate("medicaid_ltss_csra", PERIOD)[0]) == 0.0
    assert bool(s5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # R82 P2 #1a & #2: equivalent month:2026-02 key keeps applicant's carried
    # Jan True ($0 / False), and delete_arrays on March override invalidates
    # cached CSRA & eligibility back to $0 / False.
    s4_mkey_sit = _copy_r80.deepcopy(s4_sit)
    s4_mkey_sit["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"month:2026-02": False}
    s4_mkey = Simulation(situation=s4_mkey_sit)
    assert float(s4_mkey.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_mkey.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    s4_mkey.set_input(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
        "2026-03",
        [False, False],
    )
    assert float(s4_mkey.calculate("medicaid_ltss_csra", "2026-03")[0]) > 30_000.0
    assert bool(s4_mkey.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    s4_mkey.delete_arrays(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization", "2026-03"
    )
    assert float(s4_mkey.calculate("medicaid_ltss_csra", "2026-03")[0]) == 0.0
    assert not bool(
        s4_mkey.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )

    # R82 P2 #1b: direct flag axis on household b preserves household a's carried Jan True.
    s4_dax_sit = _copy_r80.deepcopy(s4_sit)
    s4_dax_sit["people"]["b"].pop(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization", None
    )
    s4_dax_sit["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "min": 0,
                "max": 1,
                "count": 2,
                "index": 1,
            }
        ]
    ]
    s4_dax = Simulation(situation=s4_dax_sit)
    _csra_dax = s4_dax.calculate("medicaid_ltss_csra", "2026-02")
    _elig_dax = s4_dax.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
    assert float(_csra_dax[0]) == 0.0 and float(_csra_dax[2]) == 0.0
    assert not bool(_elig_dax[0]) and not bool(_elig_dax[2])

    # R83 P2 #1a: a has "2026-02": True while b has "month:2026-02": False -> a stays $0 / False.
    s4_r83_1a_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_1a_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-02": True}
    s4_r83_1a_sit["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"month:2026-02": False}
    s4_r83_1a = Simulation(situation=s4_r83_1a_sit)
    assert float(s4_r83_1a.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert not bool(
        s4_r83_1a.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    assert float(s4_r83_1a.calculate("medicaid_ltss_csra", "2026-02")[1]) > 32_000.0
    assert bool(
        s4_r83_1a.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[1]
    )

    # R83 P2 #1b: target="b" axis sweeps Core's default index 0 (a), preserving b's carried Jan True.
    s4_r83_1b_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_1b_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    s4_r83_1b_sit["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    s4_r83_1b_sit["people"]["b"]["medicaid_ltss_individual_countable_resources"] = {
        "2026-02": 30_000
    }
    s4_r83_1b_sit["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "min": 0,
                "max": 1,
                "count": 2,
                "target": "b",
            }
        ]
    ]
    s4_r83_1b = Simulation(situation=s4_r83_1b_sit)
    _csra_1b = list(s4_r83_1b.calculate("medicaid_ltss_csra", "2026-02"))
    assert (
        _csra_1b[0] > 32_000.0
        and _csra_1b[1] == 0.0
        and _csra_1b[2] == 0.0
        and _csra_1b[3] == 0.0
    )
    assert list(
        s4_r83_1b.calculate("medicaid_ltss_csra_resource_eligible", "2026-02").astype(
            bool
        )
    ) == [True, False, False, False]

    # R83 P2 #1c: scalar default_period="2026-01" True on a + indexed Feb sweep on a honors False cell.
    s4_r83_1c_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_1c_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = True
    s4_r83_1c_sit["people"]["b"].pop(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization", None
    )
    s4_r83_1c_sit["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "min": 0,
                "max": 1,
                "count": 2,
                "index": 0,
            }
        ]
    ]
    _sb_r83 = SimulationBuilder()
    _sb_r83.set_default_period("2026-01")
    s4_r83_1c = _sb_r83.build_from_dict(system, s4_r83_1c_sit)
    _el_1c = list(
        s4_r83_1c.calculate("medicaid_ltss_csra_resource_eligible", "2026-02").astype(
            bool
        )
    )
    assert (_el_1c[0], _el_1c[2]) == (True, False)

    # R83 P2 #2: child.get_holder(flag).delete_arrays("2026-03", branch_name="default")
    # invalidates child's cached CSRA & eligibility while preserving parent's override.
    s4_r83_2_sit = _copy_r80.deepcopy(s4_sit)
    s4_r83_2_sit["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True, "2026-03": False}
    s4_r83_2 = Simulation(situation=s4_r83_2_sit)
    ch_r83_2 = s4_r83_2.get_branch("ch_r83_2")
    assert bool(
        ch_r83_2.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    ch_r83_2.get_holder(
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ).delete_arrays("2026-03", branch_name="default")
    assert float(ch_r83_2.calculate("medicaid_ltss_csra", "2026-03")[0]) == 0.0
    assert not bool(
        ch_r83_2.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    assert bool(
        s4_r83_2.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )

    # R84 P2 #1-#3: Null period alias skips None, tuple axes & negative index
    # match Core, and COW helper preserves bracket cache invalidation & isolates
    # indexed scale mutations.
    _s84_base = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-02": False
                },
                "medicaid_ltss_individual_countable_resources": {"2026-02": 10_000.0},
                "medicaid_ltss_csra_resources_awaiting_transfer": {"2026-02": 8_000.0},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-02": False
                },
                "medicaid_ltss_individual_countable_resources": {"2026-02": 10_000.0},
                "medicaid_ltss_csra_resources_awaiting_transfer": {"2026-02": 8_000.0},
            },
        },
        "marital_units": {"ma": {"members": ["a"]}, "mb": {"members": ["b"]}},
        "households": {
            "ha": {"members": ["a"], "state_code": {YEAR: "AZ"}},
            "hb": {"members": ["b"], "state_code": {YEAR: "AZ"}},
        },
    }
    _s84_null = _copy_r80.deepcopy(_s84_base)
    _s84_null["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {
        "2026-02": True,
        "month:2026-02": None,
    }
    _s84_null["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-02": False}
    _sim84_n = Simulation(situation=_s84_null)
    assert float(_sim84_n.calculate("medicaid_ltss_csra", "2026-02")[0]) == 0.0
    assert list(
        _sim84_n.calculate("medicaid_ltss_csra_resource_eligible", "2026-02").astype(
            bool
        )
    ) == [False, True]

    _s84_tup = _copy_r80.deepcopy(_s84_base)
    _s84_tup["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_tup["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_tup["axes"] = (
        (
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "index": 0,
                "min": 0,
                "max": 1,
                "count": 2,
            },
        ),
    )
    assert list(
        Simulation(situation=_s84_tup)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [True, False, False, False]

    _s84_neg = _copy_r80.deepcopy(_s84_base)
    _s84_neg["people"]["a"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_neg["people"]["b"][
        "az_medicaid_ltss_pre_sept_30_1989_institutionalization"
    ] = {"2026-01": True}
    _s84_neg["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "index": -1,
                "min": 0,
                "max": 0,
                "count": 1,
            }
        ]
    ]
    assert list(
        Simulation(situation=_s84_neg)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [False, True]

    # R85 P2 #1-#5: Perpendicular negative-index & np.int64 pre-1989 axes,
    # tuple monthly_age=0 axis, isolated bracket metadata, native get_child
    # bracket path traversal, and cached proxy identity across two refs.
    _s85_perp = _copy_r80.deepcopy(_s84_neg)
    _s85_perp["axes"] = [
        [
            {
                "name": "az_medicaid_ltss_pre_sept_30_1989_institutionalization",
                "period": "2026-02",
                "index": -1,
                "min": 1,
                "max": 1,
                "count": 1,
            }
        ],
        [
            {
                "name": "age",
                "period": YEAR,
                "index": 0,
                "min": 75,
                "max": 76,
                "count": 2,
            }
        ],
    ]
    assert list(
        Simulation(situation=_s85_perp)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [False, False, False, False]

    _s85_np = _copy_r80.deepcopy(_s84_neg)
    _s85_np["axes"][0][0]["index"] = np.int64(1)
    assert list(
        SimulationBuilder()
        .build_from_entities(system, _s85_np)
        .calculate("medicaid_ltss_csra_resource_eligible", "2026-02")
        .astype(bool)
    ) == [False, True]

    _s85_ma_tup = {
        "people": {
            "p": {
                "age": {YEAR: 40},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "medicaid_ltss_is_hospital_inpatient": {"2026-07": True},
                "medicaid_ltss_is_temporary_hospitalization_from_imd": {
                    "2026-07": True
                },
                "medicaid_ltss_countable_income": {"2026-07": 1_000.0},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        "axes": (
            (
                {
                    "name": "monthly_age",
                    "period": "2026-07",
                    "index": 0,
                    "min": 0,
                    "max": 0,
                    "count": 1,
                },
            ),
        ),
    }
    _sim85_ma = Simulation(situation=_s85_ma_tup)
    assert (
        _sim85_ma.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _sim85_ma.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-07")[
            0
        ]
    )

    # Round-86 regressions:
    # (1) Empty perpendicular axis slice (index=4 on 4 rows) must not erase
    #     AZ pre-1989 carry-forward from January into February.
    _s86_empty_ax = _copy_r80.deepcopy(_s85_perp)
    _s86_empty_ax["axes"][0][0]["index"] = 4
    _sim86_empty = Simulation(situation=_s86_empty_ax)
    assert list(
        _sim86_empty.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-02"
        ).astype(bool)
    ) == [False, False, False, False]
