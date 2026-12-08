"""Invariant and regression tests for Batch 10 (LA, WV, MD) institutional Medicaid LTSS financial screens."""

import gc

import numpy as np
import pytest

from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system


@pytest.fixture(autouse=True)
def _release_simulation_memory():
    yield
    gc.collect()


PERIOD = "2026-07"
YEAR = "2026"
FINANCIAL = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.financial
HOME_EQUITY = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
SSI = system.parameters.gov.ssa.ssi


def test_batch10_round2_and_3_python_regressions():
    """Verify Batch 10 Round-2/Round-3 Python regressions."""
    import numpy as np
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P1 #4): June-only direct gross $132,000.02 residual must NOT leak into July annual pension fallback ($3,220 -> $200 exact pass).
    sim_res = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "taxable_private_pension_income": {YEAR: 38_640},
                    "medicaid_ltss_gross_unearned_income": {"2026-06": 132_000.02},
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 131_800,
                        "2026-07": 3_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert bool(sim_res.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # 2 (P1 #5): Reforms computing state/local aid and cost_of_care bypass explicit-input month markers.
    class WvAidAndCareReform(Reform):
        def apply(self):
            class medicaid_ltss_state_local_needs_based_assistance(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 500.0)

            class medicaid_ltss_cost_of_care(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0)

            self.update_variable(medicaid_ltss_state_local_needs_based_assistance)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_ref = Simulation(
        reform=WvAidAndCareReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_720},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert bool(sim_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 3 (P1 #6): MD direct $132,000.08 CSRA agrees between pathway and resource gate; snapshot_share=0.499 reform honored.
    sim_md_csra = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.08},
                    "medicaid_ltss_countable_resources_cents": {PERIOD: 200_000},
                    "medicaid_ltss_community_spouse_countable_resources_cents": {
                        PERIOD: 13_200_008
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_csra.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        sim_md_csra.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    sim_md_share = Simulation(
        reform=Reform.from_dict(
            {
                "gov.hhs.medicaid.eligibility.long_term_care.financial.federal.csra.snapshot_share": {
                    "2026-01-01.2026-12-31": 0.499
                }
            },
            country_id="us",
        ),
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 20_000_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 1_950},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 100_000
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_share.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_md_share.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # 4 (P1 #9): Mixed simulation with direct individual_countable_income on A preserves B's derived income & routing.
    sim_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {
                        f"2026-{m:02d}": 3_000 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_800 for m in range(7, 13)
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_400 for m in range(7, 13)
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert list(
        sim_mix.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == [
        3_000.0,
        2_500.0,
    ]
    assert list(
        sim_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]
    assert list(sim_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        False,
        True,
    ]

    # 5 (P1 #10): MD respects direct medicaid_ltss_mmmna override in CSMA calculation.
    sim_mmmna = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_mmmna": {PERIOD: 4_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 3_500},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_609},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert bool(sim_mmmna.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch10_round3_regressions():
    """Guard all 10 Batch 10 Round-3 P1 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # P1 #1: LA birth_year=2008 + birth_month=11 without explicit age -> July applicant is 17 -> UNMODELED.
    sim_la = Simulation(
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 2008},
                    "social_security_birth_month": {YEAR: 11},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "la_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
        }
    )
    assert (
        sim_la.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )

    # P1 #2: WV exact direct gross $132,000.00 wins over unused reported $132,000.02 -> $200 pass.
    sim_wv_dir = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 132_000.00},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.00},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert bool(sim_wv_dir.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: Prior month's care-cost residual does not leak into July reform-calculated cost of care.
    class _WvCocReform(Reform):
        def apply(self):
            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed cost of care"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_cost_of_care)

    sim_wv_ref = Simulation(
        reform=_WvCocReform,
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 132_000.01,
                        PERIOD: 3_220.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-06": 132_000.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert bool(sim_wv_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #4: MD routing honors medicaid_ltss_csra abolition -> $2,300 routes to MN & passes $2,500.
    class _MdAbolCsraReform(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_csra")
            abol_p = Parameter(
                "gov.abolitions.medicaid_ltss_csra",
                data={"values": {"2026-01-01": True}},
            )
            if "medicaid_ltss_csra" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child("medicaid_ltss_csra", abol_p)

    sim_md_abol = Simulation(
        reform=_MdAbolCsraReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 200_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 1_950},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 350},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_abol.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_md_abol.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P1 #6: MD does not double-deduct bank interest from direct aggregate countable_income override.
    sim_md_agg = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {
                        f"2026-{m:02d}": 3_209 for m in range(7, 13)
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 3_050 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(sim_md_agg.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #7: MD honors medicaid_ltss_individual_countable_income overrides supplied via simulation axes.
    sim_md_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_income",
                        "min": 4_000,
                        "max": 5_000,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_md_ax.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_md_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]

    # P1 #8: Sparse medicaid_ltss_mmmna override on applicant 1 preserves modeled MMMNA on applicant 2.
    sim_md_m2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_mmmna": {PERIOD: 4_000},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 3_500},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_609},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_000},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert list(
        sim_md_m2.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # P1 #9: Deleting medicaid_ltss_cost_of_care preserves caller-supplied explicit pathway.
    sim_del_p = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 4_000},
                    "medicaid_ltss_financial_pathway": {PERIOD: "SPECIAL_INCOME"},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    sim_del_p.delete_arrays("medicaid_ltss_cost_of_care", PERIOD)
    assert (
        sim_del_p.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )


def test_batch10_round4_regressions():
    """Guard all 8 P1 and P2 #1/#3 Batch 10 Round-4 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # P1 #3a: MD routing and CSRA resource gate agree at exact float64 equality ($2,000 + $132,000.06 vs $132,000.06 CSRA).
    sim_md_eq = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 132_000.06
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.06},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_eq.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_md_eq.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # P1 #3b + P2 #1: Parameter-only CSRA abolition (no neutralize_variable) with direct $132,000.01 CSRA & exact snapshot cents.
    param_only_csra_abol = Reform.from_dict(
        {"gov.abolitions.medicaid_ltss_csra": {"2026-01-01.2026-12-31": True}},
        country_id="us",
    )

    sim_md_abol_dir = Simulation(
        reform=param_only_csra_abol,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.01},
                    "medicaid_ltss_countable_resources": {PERIOD: 1_500},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_abol_dir.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        sim_md_abol_dir.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    sim_md_abol_snap = Simulation(
        reform=param_only_csra_abol,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 20_000_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 1_950},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 350},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_abol_snap.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_md_abol_snap.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P1 #4: Parameter-only abolition of medicaid_ltss_mmmna zeroes MD ordinary CSMA deduction ($3,609 - $109 = $3,500 > $3,000 -> fail).
    param_only_mmmna_abol = Reform.from_dict(
        {"gov.abolitions.medicaid_ltss_mmmna": {"2026-01-01.2026-12-31": True}},
        country_id="us",
    )

    sim_md_mmmna_abol = Simulation(
        reform=param_only_mmmna_abol,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_205},
                    "md_medicaid_ltss_income_made_available_to_spouse": {PERIOD: 500},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_609},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert float(sim_md_mmmna_abol.calculate("medicaid_ltss_mmmna", PERIOD)[0]) == 0.0
    assert not bool(
        sim_md_mmmna_abol.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # P1 #5: Direct WV gross-income input on A preserves B's reported $3,500 -> MN & ineligible without care cost.
    sim_wv_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 1_500},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert list(
        sim_wv_mix.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == [1_500.0, 3_500.0]
    assert list(
        sim_wv_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_wv_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # P1 #6: WV reform returning $3,220 gross unearned ignores unused $132,000.02 reported residual -> $200 pass.
    class _WvGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed gross unearned income"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_220.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_wv_gref = Simulation(
        reform=_WvGrossReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert bool(sim_wv_gref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #7: WV countable-income axis preserves exact cents above $131,072 ($132,000.01 vs $132,000.02 -> [True, False]).
    sim_wv_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_800.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_income",
                        "min": 132_000.01,
                        "max": 132_000.02,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_wv_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # P1 #8: Post-calculation set_input on reported gross invalidates derived gross, QIT-adjusted, and eligibility.
    sim_wv_edit = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_250},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert not bool(
        sim_wv_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_wv_edit.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [3_220.0]
    )
    assert float(
        sim_wv_edit.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_220.0)
    assert bool(sim_wv_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch10_round5_regressions():
    """Verify all 9 Batch 10 Round-5 P1 fixes and P2 #1 guardianship start date."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person
    from policyengine_us.system import system as _us_sys

    # 1 (P1 #1): Livingston Parish county_fips "22063" auto-derives URBAN ($100 MNIES) under SPA LA-23-0002 & OMB 23-01.
    la_liv = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_985.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22063"},
                }
            },
        }
    )
    assert (
        la_liv.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    assert bool(la_liv.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    assert (
        bool(
            la_liv.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
        )
        is True
    )

    # 2 (P1 #2): MD continuing-transfer gate preserves cents ($134,500.07 - $132,000.06 = $2,500.01 > $2,500 FAIL).
    md_cont = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 134_500.07},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 132_001.0
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        bool(md_cont.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is False
    )
    assert (
        bool(
            md_cont.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
                0
            ]
        )
        is False
    )

    # 3 (P1 #3): Shadowed upstream MD spouse-resource input ($132,000.07) cannot overwrite direct override residual ($132,000.06).
    md_shadow = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 132_000.06
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 132_000.07
                    },
                    "medicaid_ltss_csra": {PERIOD: 132_000.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        md_shadow.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )

    # 4 (P1 #4): Reformed MD MMMNA formula ($2,705.00) does not inherit unused override's residual ($2,705.01).
    class _MdMmmna2705Reform(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,705 MMMNA"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_705.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_mmmna)

    md_ref_mmmna = Simulation(
        reform=_MdMmmna2705Reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_814.0},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        PERIOD: 2_705.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                    "medicaid_ltss_mmmna_override": {PERIOD: 2_705.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        bool(md_ref_mmmna.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # 5 (P1 #5): WV gross-income input precedence matches between construction and set_input under reform.
    class _WvGross3220Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $3,220 gross"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_220.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    wv_ref_construct = Simulation(
        reform=_WvGross3220Reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_250.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    assert (
        bool(wv_ref_construct.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )

    # 6 (P1 #6): WV does NOT attach reported-income residual ($132,000.02) to explicitly supplied QIT ($132,000.015625).
    wv_qit_direct = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_qit_adjusted_unearned_income": {
                        PERIOD: 132_000.015625
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.015625},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(wv_qit_direct.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # 7 (P1 #7): 23-point float32-endpoint axis computes residual against Core's ACTUAL stored float32 array.
    wv_ax_23 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 132_187.48},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "min": float(np.float32(132_007.15625)),
                        "max": float(np.float32(132_807.796875)),
                        "count": 23,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # Midpoint index 11 is exact 132407.4765625; - $20 - $132,187.48 = $199.9965625 <= $200 -> True.
    assert (
        bool(wv_ax_23.calculate("is_medicaid_ltss_income_eligible", PERIOD)[11]) is True
    )

    # 8 (P1 #8): WV annual pension edit and direct QIT edit both invalidate cached eligibility.
    wv_pen = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 39_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(wv_pen.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )
    wv_pen.set_input("taxable_private_pension_income", YEAR, [38_640.0])
    assert bool(wv_pen.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True

    wv_qit_edit = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 3_250.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(wv_qit_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    wv_qit_edit.set_input(
        "medicaid_ltss_qit_adjusted_unearned_income", PERIOD, [3_220.0]
    )
    assert (
        bool(wv_qit_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # 9 (P1 #9): MD therapeutic-work PNA cap tracks p.md.medically_needy.income_level under reform.
    md_mnil_300 = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.income_level": {
                "2026-01-01.2026-12-31": 300.0
            }
        },
        country_id="us",
    )
    md_work_ref = Simulation(
        reform=md_mnil_300,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_450.0},
                    "md_medicaid_ltss_icf_iid_therapeutic_work_pna": {PERIOD: 500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_100.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        bool(md_work_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )

    # P2 #1: MD guardianship fee PNA parameter is $0 before statutory Oct. 1, 2016 effective date.
    assert (
        float(
            _us_sys.parameters(
                "2016-09-30"
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.guardianship_fee_cap
        )
        == 0.0
    )
    assert (
        float(
            _us_sys.parameters(
                "2016-10-01"
            ).gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.guardianship_fee_cap
        )
        == 50.0
    )


def test_batch10_round6_regressions():
    """Verify all 10 Batch 10 Round-6 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: MD does NOT deduct bank interest before the federal 300% gross cap ($3,000 -> MN, not SPECIAL_INCOME).
    sim_md_gross = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 50.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_gross.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )

    # P1 #2: MD does NOT double-deduct bank interest from direct countable_income under reform.
    class _CiNoopReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed CI"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_md_ref = Simulation(
        reform=_CiNoopReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {
                        f"2026-{m:02d}": 3_109.0 for m in range(7, 13)
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_960.0 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    # COMAR 10.09.24.07K(1) + .10D(6): $3,109 - $20 general - $109 PNA = $2,980 > $2,960 -> False (must NOT double-deduct $50 bank interest to $2,930!).
    assert (
        bool(sim_md_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )

    # P1 #3: MD pathway honors awaiting-transfer precision residual ($134,000.02 - $132,000.02 = $2,000 -> SPECIAL_INCOME).
    sim_md_await = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_csra": {PERIOD: 140_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 134_000.02
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 132_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert (
        sim_md_await.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # P1 #4: LA and WV continuing transfers preserve cents ($134,000.07 - $132,000.06 = $2,000.01 -> False).
    for st_c in ("LA", "WV"):
        sim_cont = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_has_community_spouse": {PERIOD: True},
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            PERIOD: False
                        },
                        "medicaid_ltss_csra": {PERIOD: 140_000.0},
                        "medicaid_ltss_individual_countable_resources": {
                            PERIOD: 134_000.07
                        },
                        "medicaid_ltss_csra_resources_awaiting_transfer": {
                            PERIOD: 132_000.06
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st_c}}},
            }
        )
        assert (
            bool(sim_cont.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
            is False
        ), f"Expected False for {st_c} $2,000.01 continuing balance"

    # P1 #5: Shared couple resource gate sums BOTH spouses' residuals (TX $1,000.01 + $1,999.99 = $3,000 -> [True, True]).
    sim_tx_cpl = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.01},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 2},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_999.99},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "TX"}}},
        }
    )
    assert list(
        sim_tx_cpl.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]

    # P1 #6: Unused sparse MMMNA override does NOT corrupt direct MMMNA residual under reform.
    class _MmmnaReform(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed MMMNA"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_700.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_mmmna)

    sim_mmmna_sep = Simulation(
        reform=_MmmnaReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {
                        PERIOD: 1_000.0
                    },
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        PERIOD: 5_000.0
                    },
                    "medicaid_ltss_mmmna": {PERIOD: 2_705.01},
                    "medicaid_ltss_mmmna_override": {PERIOD: 2_705.02},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_185.99},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    # CSMA = 2705.01 - 1000 = 1705.01; avail = 4000 - 109 - 1705.01 = 2185.99 <= 2185.99 -> True!
    assert (
        bool(sim_mmmna_sep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P1 #7: WV direct QIT unearned inputs preserve exact cents ($132,000.01 passes, $132,000.02 fails).
    sim_wv_qit_c = Simulation(
        situation={
            "people": {
                "pass_01": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 132_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.01},
                },
                "fail_02": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 132_000.02},
                    "medicaid_ltss_cost_of_care": {PERIOD: 131_780.01},
                },
            },
            "marital_units": {
                "m1": {"members": ["pass_01"]},
                "m2": {"members": ["fail_02"]},
            },
            "households": {
                "h1": {"members": ["pass_01"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["fail_02"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_wv_qit_c.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # P1 #8: 23-point WV axis preserves index 17 float64 correction ($199.9990909 <= $200 -> True).
    sim_wv_ax23 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 93_446.41},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "index": 0,
                        "min": 3_000.0,
                        "max": 120_333.0,
                        "count": 23,
                    }
                ]
            ],
        }
    )
    assert (
        bool(sim_wv_ax23.calculate("is_medicaid_ltss_income_eligible", PERIOD)[17])
        is True
    )

    # P1 #9: Editing LA county_fips invalidates cached la_medicaid_ltss_parish_region & eligibility.
    sim_la_edit = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_115.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    # 3115 - 20 - 3000 = $95 > $92 RURAL -> False.
    assert (
        bool(sim_la_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    sim_la_edit.set_input("county_fips", YEAR, ["22063"])
    assert (
        sim_la_edit.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )
    assert (
        bool(sim_la_edit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P1 #10: Deleting WV direct QIT input invalidates cached eligibility ($3,220 -> $3,250 pension -> False).
    sim_wv_del = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 39_000.0},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 3_220.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert (
        bool(sim_wv_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )
    sim_wv_del.delete_arrays("medicaid_ltss_qit_adjusted_unearned_income", PERIOD)
    assert (
        bool(sim_wv_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )


def test_batch10_round7_regressions():
    """Verify all 7 Batch 10 Round-7 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: In a mixed reform simulation, one person's direct countable income does NOT suppress
    # MD bank-interest deduction for a second person who did not supply direct countable income.
    class _CiNoopReform2(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed CI"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_md_mix = Simulation(
        reform=_CiNoopReform2,
        situation={
            "people": {
                "direct_ci": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {
                        f"2026-{m:02d}": 3_109.0 for m in range(7, 13)
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_960.0 for m in range(7, 13)
                    },
                },
                "gross_with_interest": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_159.0},
                    "md_medicaid_ltss_excluded_bank_interest": {
                        f"2026-{m:02d}": 50.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 3_000.0 for m in range(7, 13)
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["direct_ci"]},
                "m2": {"members": ["gross_with_interest"]},
            },
            "households": {
                "h1": {"members": ["direct_ci"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["gross_with_interest"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    # Person 0 (direct countable_income): 3109 - 109 PNA = 3000 > 2960 -> False (no double-deduction of $50 interest or $20).
    # Person 1 (reformed countable_income): 3159 - 50 interest - 109 PNA = 3000 <= 3000 -> True!
    assert [
        bool(x)
        for x in sim_md_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [False, True]

    # P1 #2: Resource axis corrections (> 0.51 ULP & > 4 ULP) preserved on awaiting-transfer & MD pathway.
    sim_ax_res = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_csra": {PERIOD: 150_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 95_666.41},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra_resources_awaiting_transfer",
                        "period": PERIOD,
                        "index": 0,
                        "min": 3_000.0,
                        "max": 120_333.0,
                        "count": 23,
                    }
                ]
            ],
        }
    )
    # At index 17: exact float64 awaiting = 3000 + 17*(117333/22) = 93666.4090909...
    # Balance = 95666.41 - 93666.4090909 = 2000.000909 > 2000 -> False!
    assert (
        bool(sim_ax_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[17])
        is False
    )

    # P1 #3: LA court-ordered prior CSRA award preserves exact cents ($164,660.07 - $162,660.07 = $2,000 -> True).
    sim_la_award = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "la_medicaid_ltss_prior_csra_award": {PERIOD: 162_660.07},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 164_660.07
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 162_660.07
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
        }
    )
    assert (
        bool(sim_la_award.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
        is True
    )

    # P1 #4: Inactive WV gross-income sparse override does NOT overwrite direct gross input's residual.
    class _GrossUReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed gross unearned"

                def formula(person, period, parameters):
                    return np.full(person.count, 500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    sim_wv_sep_g = Simulation(
        reform=_GrossUReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 134_000.01},
                    "medicaid_ltss_gross_unearned_income_override": {
                        PERIOD: 134_000.02
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 133_780.01},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        },
    )
    # 134000.01 - 20 - 133780.01 = $200.00 <= $200 -> True!
    assert (
        bool(sim_wv_sep_g.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P1 #5: WV special-income cap honors direct QIT-adjusted residuals ($300,000.00 -> SPECIAL_INCOME; $300,000.01 -> MN).
    sim_wv_cap = Simulation(
        situation={
            "people": {
                "at_cap": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 300_000.00},
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.00},
                },
                "over_cap": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 300_000.01},
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.00},
                },
            },
            "marital_units": {
                "m1": {"members": ["at_cap"]},
                "m2": {"members": ["over_cap"]},
            },
            "households": {
                "h1": {"members": ["at_cap"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["over_cap"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_wv_cap.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert [
        bool(x)
        for x in sim_wv_cap.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [True, False]

    # P1 #6: Standalone LA parish cache refreshes on county_fips set_input and named-branch delete_arrays.
    sim_parish = Simulation(
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    assert (
        sim_parish.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "RURAL"
    )
    sim_parish.set_input("county_fips", YEAR, ["22063"])
    assert (
        sim_parish.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )
    br_p = sim_parish.get_branch("la_parish_del")
    assert (
        br_p.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    br_p.get_holder("county_fips").delete_arrays(YEAR, branch_name="la_parish_del")
    assert (
        br_p.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    # Deleting on root refreshes to RURAL (unknown parish).
    sim_parish.get_holder("county_fips").delete_arrays(YEAR)
    assert (
        sim_parish.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "RURAL"
    )

    # P1 #7: Deleting annual unemployment_compensation clears total_unemployment_compensation & LTSS gross on root & branch.
    sim_uc = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "unemployment_compensation": {YEAR: 39_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WV"}}},
        }
    )
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_250.0)
    br_uc = sim_uc.get_branch("uc_del_br")
    br_uc.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert float(
        br_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    br_uc.get_holder("unemployment_compensation").delete_arrays(
        YEAR, branch_name="uc_del_br"
    )
    assert float(
        br_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(3_250.0)
    sim_uc.get_holder("unemployment_compensation").delete_arrays(YEAR)
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(0.0)


def test_batch10_round8_regressions():
    """Verify Batch 10 Round-8 fixes: per-person MD countable-income axis markers (P1-A), O(1) epoch invalidation preserving parent caches (P1-B & P2-A), and income-gate multi-point float32 axis residual precision."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # P1-A: Axis on index 0 targeting medicaid_ltss_countable_income must NOT suppress person 1's MD bank-interest deduction.
    sim_md_ax = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_050.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p0"]},
                "m1": {"members": ["p1"]},
            },
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "MD"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "index": 0,
                        "count": 2,
                        "min": 2_000.0,
                        "max": 3_000.0,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # COMAR 10.09.24.10D(6) (July PNA = $109): person 1 (indices 1, 3) has gross $3,050 minus $100 MD bank interest = $2,950 countable;
    # available income $2,950 - $109 PNA = $2,841 <= $2,850 care cost -> ELIGIBLE! Without per-person axis marker, bank interest would be suppressed -> $3,050 - $109 = $2,941 > $2,850 (False).
    elig_md = sim_md_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    assert bool(elig_md[1]) and bool(elig_md[3])
    # Verify person 1's explicit marker stayed False while person 0's is True.
    mk_md = sim_md_ax.calculate(
        "medicaid_ltss_countable_income_explicit_marker", PERIOD
    )
    assert list(mk_md.astype(bool)) == [True, False, True, False]

    # P1-B & P2-A: Child-branch mutation invalidates child branch WITHOUT wiping parent branch's cached values.
    sim_parent = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22071"},
                }
            },
        }
    )
    assert (
        sim_parent.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )
    br_child = sim_parent.get_branch("child_only_inv")
    br_child.set_input("county_fips", YEAR, ["22003"])
    # Parent's cached array on "default" must still be present (not wiped by child mutation).
    par_h = sim_parent.get_holder("la_medicaid_ltss_parish_region")
    assert par_h.get_array(PERIOD, branch_name="default") is not None
    assert (
        br_child.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    # Deleting child override restores inherited URBAN on child while parent remains intact.
    br_child.get_holder("county_fips").delete_arrays(YEAR, branch_name="child_only_inv")
    assert (
        br_child.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    assert par_h.get_array(PERIOD, branch_name="default") is not None

    # P1-B: Full-system branch delete_arrays sweep (as in marginal_tax_rate) stays O(1) per hook call on plain & LTSS households.
    sim_plain_mtr = Simulation(
        situation={
            "people": {"a": {"age": {YEAR: 35}, "employment_income": {YEAR: 50_000}}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "LA"}}},
        }
    )
    br_plain = sim_plain_mtr.get_branch("mtr_sweep_plain")
    in_vars_p = set(getattr(br_plain, "input_variables", []))
    for vn in list(br_plain.tax_benefit_system.variables)[:200]:
        if vn not in in_vars_p:
            br_plain.delete_arrays(vn)
    assert getattr(sim_plain_mtr, "_ltss_derived_cache_epoch", 0) == 0

    # P2-A: Multi-point float32 axis on income-gate gross income preserves exact cents above $131,072.
    sim_inc_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 149_871.02 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 3,
                        "min": 150_000.01,
                        "max": 150_000.03,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # COMAR 10.09.24.07K(1) + .10D(6): July $20 general + $109 PNA; care cost = $149,871.02 -> break-even gross = $149,871.02 + $20 + $109 = $150,000.02.
    # Axis points: [$150,000.01 (True), $150,000.02 (True), $150,000.03 (False)].
    assert list(
        sim_inc_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False]


def test_batch10_round9_regressions():
    """Batch 10 Round-9 regressions: child.delete_arrays preserves parent caches/epoch,
    clone() does not share invalidation state, MD mixed sparse+direct & $0 direct countable
    income under reform, MD reformed $2,000 aggregate ignores unused individual residual,
    WV acute hospital inpatient excludes projected care, VA reported gross + sparse override
    precedence, Holder._set(..., derived=True) epoch tracking, and descending 50-point axis."""
    # P1 #1: Public child.delete_arrays() does NOT evict live parent LTSS cache or bump parent epoch.
    sim_par = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    assert (
        sim_par.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    par_h = sim_par.get_holder("la_medicaid_ltss_parish_region")
    par_epoch_before = getattr(sim_par, "_input_epoch", 0)
    ch_del = sim_par.get_branch("public_delete_child")
    ch_del.set_input("county_fips", YEAR, ["22071"])
    assert (
        ch_del.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    ch_del.delete_arrays("county_fips")
    assert par_h.get_array(PERIOD, branch_name="default") is not None
    assert getattr(sim_par, "_input_epoch", 0) == par_epoch_before
    assert (
        ch_del.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )

    # P1 #2: clone() edit must NOT suppress original simulation's subsequent upstream edit.
    sim_orig = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    assert (
        sim_orig.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    sim_clone = sim_orig.clone()
    sim_clone.set_input("county_fips", YEAR, ["22071"])
    assert (
        sim_clone.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    sim_orig.set_input("county_fips", YEAR, ["22071"])
    assert (
        sim_orig.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )

    # P2 #1: Holder._set(..., derived=True) (used by simulation dump restore) tracks epoch so upstream edit invalidates.
    sim_rest = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22003"},
                }
            },
        }
    )
    from policyengine_core import periods as _pe_p

    rest_h = sim_rest.get_holder("la_medicaid_ltss_parish_region")
    enum_cls = rest_h.variable.possible_values
    rest_h._set(
        _pe_p.period(PERIOD),
        enum_cls.encode(np.array(["RURAL"])),
        branch_name="default",
        derived=True,
    )
    assert getattr(sim_rest, "_ltss_derived_cache_epoch", 0) > 0
    sim_rest.set_input("county_fips", YEAR, ["22071"])
    assert (
        sim_rest.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )

    # P1 #3 & P1 #5: MD mixed sparse + direct countable income (including explicit $0) under reform,
    # and VA reported gross + sparse override precedence matching Batch 9.
    from policyengine_us.model_api import MONTH, Person, Reform, Variable

    class _MdVarReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_reported_gross_unearned_income", period)
                        + 600.0
                    )

            self.update_variable(medicaid_ltss_countable_income)

    sim_md_mix = Simulation(
        reform=_MdVarReform,
        situation={
            "people": {
                "p_reformed": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_200.0},
                },
                "p_direct_high": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                },
                "p_direct_zero": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p_reformed"]},
                "m1": {"members": ["p_direct_high"]},
                "m2": {"members": ["p_direct_zero"]},
            },
            "households": {
                "h0": {
                    "members": ["p_reformed", "p_direct_high", "p_direct_zero"],
                    "state_code": {YEAR: "MD"},
                }
            },
        },
    )
    # p_reformed uses reformed countable income $2,600 (differs from $2,000 gross; $2,600 - $109 = $2,491 > $2,200 -> False);
    # p_direct_high uses explicit $4,000 (> $2,500 -> False, NOT gross $2,000);
    # p_direct_zero uses explicit $0 (<= $2,500 -> True, NOT gross $4,000).
    assert list(
        sim_md_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, True]

    sim_va_ov = Simulation(
        situation={
            "people": {
                "p_other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p_va": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p_other"]},
                "m1": {"members": ["p_va"]},
            },
            "households": {
                "h0": {
                    "members": ["p_other", "p_va"],
                    "state_code": {YEAR: "VA"},
                    "county_fips": {YEAR: "51001"},
                }
            },
        }
    )
    # VA July 2026 Group I MNIL = $421.94; reported gross $4,000 - $20 - $2,600 = $1,380 > $421.94 -> False
    # (sparse countable_income override does not replace reported gross when gross is supplied).
    assert not bool(sim_va_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # P1 #4: MD reformed aggregate countable_resources ($2,000) ignores unused individual resource residual ($2,000.00003)
    # in BOTH pathway AND csra_resource_eligible.
    class _MdAggResReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 2_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_resources)

    sim_md_res = Simulation(
        reform=_MdAggResReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 2_000.00003
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_res.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_md_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # P2 #2: Descending 50-point float32 axis on MD $2,952.22 care boundary preserves float64 cent precision.
    sim_desc_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_932.22 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 50,
                        "min": 3_061.47,
                        "max": 3_060.98,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    # Descending grid from 3061.47 down to 3060.98 in -0.01 steps; break-even is 2932.22 + 20 + 109 = 3061.22 (index 25).
    # Indices 0..24 (> 3061.22) must be False; indices 25..49 (<= 3061.22) must be True.
    desc_elig = list(
        sim_desc_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )
    assert desc_elig == [False] * 25 + [True] * 25


def test_batch10_round10_regressions():
    """Verify Batch 10 Round-10 Core-integration fixes (unchanged perturbation branch keeping sparse countable income & post-build cost_of_care markers, deleting MD countable income clearing explicit marker, MD represented community spouse float64 residual alignment, Core branch snapshot & no-op write cache preservation, 501-point descending float32 axis residual, and non-LA zero parish CSV lookup)."""
    from unittest.mock import patch

    from policyengine_us.variables.household.marginal_tax_rate_helpers import (
        create_perturbed_branch,
    )

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Unchanged perturbation branch keeps sparse medicaid_ltss_countable_income override.
    sim_p1a = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert bool(sim_p1a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    br_p1a = create_perturbed_branch(sim_p1a, YEAR, "unchanged_ci", {})
    assert bool(br_p1a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #1b: Post-construction set_input on cost_of_care registers its explicit marker so unchanged branch passes.
    sim_p1b = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    sim_p1b.set_input("medicaid_ltss_cost_of_care", PERIOD, [4_000.0])
    assert bool(sim_p1b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    br_p1b = create_perturbed_branch(sim_p1b, YEAR, "unchanged_coc", {})
    assert bool(br_p1b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: Deleting MD countable_income clears its explicit marker so bank-interest exclusion applies.
    sim_p2 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 50.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_p2.delete_arrays("medicaid_ltss_countable_income", PERIOD)
    assert bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #1: Parent mutation preserves child branch snapshot; parent epoch increments once;
    # no-op write preserves computed cache.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 1_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "LA"},
                    "county_fips": {YEAR: "22071"},
                }
            },
        }
    )
    assert (
        sim_br.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    ch_snap = sim_br.get_branch("snap")
    ch_snap.set_input("county_fips", YEAR, ["22071"])
    ch_snap.set_input("employment_income", YEAR, [1_000.0])
    assert (
        ch_snap.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "URBAN"
    )
    ch_ep_before = getattr(ch_snap, "_ltss_derived_cache_epoch", 0)
    par_ep_before = getattr(sim_br, "_ltss_derived_cache_epoch", 0)
    sim_br.set_input("county_fips", YEAR, ["22003"])
    assert getattr(ch_snap, "_ltss_derived_cache_epoch", 0) == ch_ep_before
    # Recomputing a single derived variable on parent increments parent's epoch by exactly 1.
    assert (
        sim_br.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[0]
        == "RURAL"
    )
    assert getattr(sim_br, "_ltss_derived_cache_epoch", 0) == par_ep_before + 1
    # Parent mutation does not wipe ch_snap's own cached la_medicaid_ltss_parish_region array,
    # and a no-op numeric write on ch_snap (same employment_income) preserves its cache.
    ch_h = ch_snap.get_holder("la_medicaid_ltss_parish_region")
    assert PERIOD in [str(p) for p in ch_h.get_known_periods(branch_name="snap")]
    ch_snap.set_input("employment_income", YEAR, [1_000.0])
    assert PERIOD in [str(p) for p in ch_h.get_known_periods(branch_name="snap")]

    # R11 P1 #7: 501-point descending np.float32 axes (both income & resource) preserve exact float64 boundaries.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as _us_sys_r11

    sim_501 = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {
                        f"2026-{m:02d}": 2_952.22 for m in range(7, 13)
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 501,
                        "min": np.float32(1_051_649.875),
                        "max": np.float32(959.8399),
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    elig_501 = sim_501.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert bool(elig_501[-2]) and bool(elig_501[-1])

    sim_501_res = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_resources",
                        "count": 501,
                        "min": np.float32(1_238_037.0),
                        "max": np.float32(23.963928),
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    res_elig_501 = sim_501_res.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    assert bool(res_elig_501[-2]) and bool(res_elig_501[-1])

    # P2 #3: Non-LA (MD/WV) populations never invoke Louisiana county FIPS CSV lookup.
    with patch(
        "policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.la_medicaid_ltss_parish_region.load_county_fips_dataset",
        side_effect=AssertionError("Non-LA screen must not load LA parish FIPS CSV"),
    ):
        sim_non_la = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            PERIOD: 3_500.0
                        },
                        "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {
                    "h": {
                        "members": ["p"],
                        "state_code": {YEAR: "MD"},
                        "county_fips": {YEAR: "24005"},
                    }
                },
            }
        )
        assert bool(sim_non_la.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #1: Public delete_arrays("medicaid_ltss_countable_income") without period clears override & marker.
    sim_del_all = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(
        sim_del_all.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_del_all.delete_arrays("medicaid_ltss_countable_income")
    assert bool(sim_del_all.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #2 + Batch 9 R20 precedence: Explicit companion override ($2,500)
    # takes precedence over a repeated source write ($3,000); once cleared via
    # -1 or delete_arrays, repeating the identical source write ($3,000) still
    # bypasses is_noop_write and invalidates cache.
    sim_ov_rew = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_450.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    sim_ov_rew.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income_override", PERIOD, [2_500.0])
    assert bool(sim_ov_rew.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert bool(sim_ov_rew.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income_override", PERIOD, [-1.0])
    sim_ov_rew.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert not bool(sim_ov_rew.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #3, #4, #5: 2-arg countable_income reform with mixed direct/formula rows,
    # consistent pathway + cap routing in LA/WV/MD, and WI gross-income isolation.
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class _TwoArgCiReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    for st_r in ("LA", "WV", "MD"):
        sim_r4 = Simulation(
            reform=_TwoArgCiReform,
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            PERIOD: 2_000.0
                        },
                        "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                    },
                    "b": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                        "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                    },
                },
                "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
                "households": {
                    "h1": {"members": ["a"], "state_code": {YEAR: st_r}},
                    "h2": {"members": ["b"], "state_code": {YEAR: st_r}},
                },
            },
        )
        assert (
            sim_r4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
                0
            ]
            == "INSTITUTIONAL_MEDICALLY_NEEDY"
        )
        assert bool(sim_r4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    class _WiIsoCiReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 1_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_wi_iso = Simulation(
        reform=_WiIsoCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        },
    )
    assert not bool(sim_wi_iso.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #6: Reformed MD community spouse resource formula does not inherit stale residual.
    class _MdSpResReform(Reform):
        def apply(self):
            class medicaid_ltss_community_spouse_countable_resources(Variable):
                def formula(person, period):
                    return np.full(person.count, 150_001.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_community_spouse_countable_resources)

    sim_sp_ref = Simulation(
        reform=_MdSpResReform,
        situation={
            "people": {
                "app": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_002.0
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                },
                "sp": {
                    "age": {YEAR: 73},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 150_000.07
                    },
                },
            },
            "marital_units": {"m": {"members": ["app", "sp"]}},
            "households": {"h": {"members": ["app", "sp"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert bool(sim_sp_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    # Exact $2,000.00 CN boundary: reformed spouse $150,001 - CSRA $150,001 leaves $2,000.00
    # -> SPECIAL_INCOME (restoring stale +$0.07 spouse residual would push to $2,000.07 MN).
    assert (
        sim_sp_ref.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )

    # R11 P1 #8: WV reported_gross_unearned_income $300,000.00 vs $300,000.01 less $297,018 excluded.
    sim_wv_rep = Simulation(
        situation={
            "people": {
                "pass_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 300_000.00
                    },
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.0},
                },
                "fail_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 300_000.01
                    },
                    "medicaid_ltss_excluded_non_income": {PERIOD: 297_018.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pass_row"]},
                "m2": {"members": ["fail_row"]},
            },
            "households": {
                "h1": {"members": ["pass_row"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["fail_row"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_wv_rep.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_wv_rep.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]

    # R11 P1 #9 & #10: LA mixed-age monthly_age=0 infant + age=75 adult isolation & non-LA UTF-8 county_str bytes.
    sim_la_mix = Simulation(
        situation={
            "people": {
                "infant": {
                    "monthly_age": {PERIOD: 0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                },
                "adult": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["infant"]},
                "m2": {"members": ["adult"]},
            },
            "households": {
                "h1": {"members": ["infant"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["adult"], "state_code": {YEAR: "LA"}},
            },
        }
    )
    sim_la_mix.set_input(
        "county_str",
        YEAR,
        np.array(
            ["LIVINGSTON_PARISH_LA", "DOÑA_ANA_COUNTY_NM".encode("utf-8")],
            dtype=object,
        ),
    )
    assert list(
        sim_la_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    assert (
        sim_la_mix.calculate("la_medicaid_ltss_parish_region", PERIOD).decode_to_str()[
            0
        ]
        == "URBAN"
    )

    # R11 P1 #12 & #13: MD 6-month application window irregular-income cap (June+July) & 6-month spenddown excess.
    sim_md_win = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0,
                        "2026-07": 3_500.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 150.0,
                        "2026-07": 150.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_300.0,
                        "2026-07": 3_300.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        }
    )
    assert not bool(sim_md_win.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # (MD L99 D(8) non-LTSS spenddown exclusion is verified in YAML Case 95.)

    # R11 P2 #1: Core SimulationBuilder branch does not leak companion input_variables to parent or sibling.
    cb_root = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    cb_b1 = cb_root.get_branch("b1")
    cb_b2 = cb_root.get_branch("b2")
    cb_b1.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert "medicaid_ltss_countable_income_override" in cb_b1.input_variables
    assert "medicaid_ltss_countable_income_override" not in cb_root.input_variables
    assert "medicaid_ltss_countable_income_override" not in cb_b2.input_variables

    # R12 P1-A, P1-B, P2 #1, P2 #2: Shared Core-parity evaluator for mixed direct +
    # reformed rows across pathway, 300% cap, and MD available income.
    class _DefinedFor3ArgCiReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _is_above_70(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Age over 70 helper"

                def formula(person, period, parameters):
                    return person("age", period.this_year) > 70

            class medicaid_ltss_countable_income(Variable):
                defined_for = "_is_above_70"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_200.0, dtype=np.float32)

            if "_is_above_70" not in self.variables:
                self.add_variable(_is_above_70)
            self.update_variable(medicaid_ltss_countable_income)

    sim_df3 = Simulation(
        reform=_DefinedFor3ArgCiReform,
        situation={
            "people": {
                "a_under70": {
                    "age": {YEAR: 66},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b_direct": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_000.0},
                },
                "c_over70_computed": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a_under70"]},
                "m2": {"members": ["b_direct"]},
                "m3": {"members": ["c_over70_computed"]},
            },
            "households": {
                "h1": {"members": ["a_under70"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b_direct"], "state_code": {YEAR: "MD"}},
                "h3": {"members": ["c_over70_computed"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_df3.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_df3.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False]

    class _AbolishCiReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            ab_p = self.parameters.gov.abolitions
            if "medicaid_ltss_countable_income" in ab_p.children:
                ab_p.medicaid_ltss_countable_income.update(
                    period="year:2026:10", value=True
                )
            else:
                ab_p.add_child(
                    "medicaid_ltss_countable_income",
                    Parameter(
                        "medicaid_ltss_countable_income",
                        {"values": {"2026-01-01": True}},
                    ),
                )

    sim_ab_ci = Simulation(
        reform=_AbolishCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_ab_ci.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        sim_ab_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    class _AddsCiReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                adds = ["medicaid_ltss_reported_gross_unearned_income"]
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_adds_ci = Simulation(
        reform=_AddsCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_adds_ci.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]
    assert list(
        sim_adds_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]

    class _IndCiMixedReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_individual_countable_income)

    for st_ind in ("LA", "WV"):
        sim_ind_mx = Simulation(
            reform=_IndCiMixedReform,
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            PERIOD: 1_000.0
                        },
                    },
                    "b": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_individual_countable_income": {PERIOD: 1_500.0},
                    },
                },
                "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
                "households": {
                    "h1": {"members": ["a"], "state_code": {YEAR: st_ind}},
                    "h2": {"members": ["b"], "state_code": {YEAR: st_ind}},
                },
            },
        )
        assert list(
            sim_ind_mx.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()
        ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]
        assert list(
            sim_ind_mx.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
                bool
            )
        ) == [False, True]

    # Tight exact $2,500.00 / $2,500.01 MD resource-axis boundary on 501-point descending float32 axis.
    sim_501_exact = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_resources",
                        "min": np.float32(1_250_000.0),
                        "max": np.float32(0.0),
                        "count": 501,
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    res_ex_arr = sim_501_exact.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    # Index 498 == $5,000.00 (False), index 499 == exact $2,500.00 (True).
    assert (not bool(res_ex_arr[498])) and bool(res_ex_arr[499])

    # 501-point descending float32 axis landing on BOTH exact $2,500.01 (False) and $2,500.00 (True).
    sim_501_cent = SimulationBuilder().build_from_entities(
        _us_sys_r11,
        {
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_individual_countable_resources",
                        "min": np.float32(2_505.00),
                        "max": np.float32(2_500.00),
                        "count": 501,
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    res_cent_arr = sim_501_cent.calculate(
        "medicaid_ltss_csra_resource_eligible", PERIOD
    ).astype(bool)
    assert (not bool(res_cent_arr[499])) and bool(res_cent_arr[500])


def test_batch10_round13_14_regressions():
    """Verify Batch 10 Round-13 & Round-14 Core-parity reform regressions."""
    from policyengine_core.variables import Variable

    # R13 P1 #1a: Mixed-row adds with household-level term evaluates cleanly via map_to.
    class _HhAddsCiReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Household

            class _hh_ltss_ci_bonus(Variable):
                value_type = float
                entity = Household
                definition_period = PE_MONTH
                label = "Household LTSS countable income bonus"

                def formula(household, period, parameters):
                    return np.full(household.count, 3_500.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                adds = ["_hh_ltss_ci_bonus"]
                formula = None

            if "_hh_ltss_ci_bonus" not in self.variables:
                self.add_variable(_hh_ltss_ci_bonus)
            self.update_variable(medicaid_ltss_countable_income)

    sim_hh_adds = Simulation(
        reform=_HhAddsCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_hh_adds.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R13 P1 #1b: All-False defined_for short-circuits before invoking formula.
    class _AllFalseDfRaisesReform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_core.variables import Variable
            from policyengine_us.entities import Person

            class _never_true_ltss(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Never true mask"

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class medicaid_ltss_countable_income(Variable):
                defined_for = "_never_true_ltss"

                def formula(person, period, parameters):
                    raise RuntimeError("Should not run when defined_for is all False")

            if "_never_true_ltss" not in self.variables:
                self.add_variable(_never_true_ltss)
            self.update_variable(medicaid_ltss_countable_income)

    sim_af_df = Simulation(
        reform=_AllFalseDfRaisesReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_af_df.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]

    # R13 P1 #1c: Declarative adds still run after variable.end on mixed-row reform.
    class _EndAddsCiReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                end = "2025-12-31"
                adds = ["medicaid_ltss_reported_gross_unearned_income"]
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_end_adds = Simulation(
        reform=_EndAddsCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_end_adds.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R13 P1 #2: Combined reform (individual=$3,500 + aggregate=individual+$100) with unrelated direct individual row.
    class _CombinedIndAggReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return (
                        person("medicaid_ltss_individual_countable_income", period)
                        + 100.0
                    )

            self.update_variable(medicaid_ltss_individual_countable_income)
            self.update_variable(medicaid_ltss_countable_income)

    sim_comb_ref = Simulation(
        reform=_CombinedIndAggReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_comb_ref.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R13 P1 #3: MD reformed aggregate countable_income ($3,500) keeps consistent precedence over direct individual input ($4,000).
    class _MdAgg3500Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_md_prec = Simulation(
        reform=_MdAgg3500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert (
        sim_md_prec.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_md_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # (Static R13 MD initial-anchor and 13-month stay policy vectors live in YAML Cases 95-96.)

    # R14 P1 #2-#6: eval_reformed_sparse_var_core parity (str(period)/options=[]/add/last_month/defined_for sibling,
    # defined_for computed-only gate, native float32 adds/subtracts, input-only carryover, direct precision residual).
    class _R14SibStrOptsLastMonthReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return (
                        person(
                            "medicaid_ltss_individual_countable_income",
                            str(period),
                            options=[],
                        )
                        + 100.0
                    )

            self.update_variable(medicaid_ltss_individual_countable_income)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_2 = Simulation(
        reform=_R14SibStrOptsLastMonthReform,
        situation={
            "people": {
                "comp": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "dirp": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["comp"]},
                "m2": {"members": ["dirp"]},
            },
            "households": {
                "h1": {"members": ["comp"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["dirp"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_2.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
    ]

    # R14 P1 #3: Direct row inside defined_for never invokes formula when all computed rows are outside defined_for.
    class _R14CompOutsideDfRaisesReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                defined_for = "is_blind"
                default_value = 0.0

                def formula(person, period, parameters):
                    raise RuntimeError(
                        "Should not run when computed rows are outside defined_for"
                    )

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_3 = Simulation(
        reform=_R14CompOutsideDfRaisesReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_3.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]

    # R14 P1 #4: adds/subtracts matches native Core float32 arithmetic regardless of unrelated direct row.
    class _R14AddsSubsF32Reform(Reform):
        def apply(self):
            from policyengine_core.periods import MONTH as PE_MONTH
            from policyengine_us.entities import Person as PE_Person

            class _r14_add_v(Variable):
                value_type = float
                entity = PE_Person
                definition_period = PE_MONTH
                label = "R14 add"

                def formula(person, period, parameters):
                    return np.full(person.count, 4_096.20, dtype=np.float32)

            class _r14_sub_v(Variable):
                value_type = float
                entity = PE_Person
                definition_period = PE_MONTH
                label = "R14 sub"

                def formula(person, period, parameters):
                    return np.full(person.count, 1_114.20, dtype=np.float32)

            for _cls in (_r14_add_v, _r14_sub_v):
                if self.get_variable(_cls.__name__) is None:
                    self.add_variable(_cls)
                else:
                    self.update_variable(_cls)

            class medicaid_ltss_countable_income(Variable):
                adds = ["_r14_add_v"]
                subtracts = ["_r14_sub_v"]
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_4 = Simulation(
        reform=_R14AddsSubsF32Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
    ]

    # R14 P1 #5: Mixed input-only reform preserves Core carryover from Jan into Feb.
    class _R14InputOnlyCarryReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                default_value = 100.0
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_5 = Simulation(
        reform=_R14InputOnlyCarryReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_countable_income": {"2026-01": 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_countable_income": {
                        "2026-01": 1_000.0,
                        "2026-02": 1_500.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WV"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WV"}},
            },
        },
    )
    assert list(
        sim_r14_5.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()
    ) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
    ]

    # R14 P1 #6: Reformed aggregate path preserves direct-input precision residual above $131,072.
    class _R14AggFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r14_6 = Simulation(
        reform=_R14AggFormulaReform,
        situation={
            "people": {
                "md_hi": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 131_072.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 130_963.01},
                },
                "md_other": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_391.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 4_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["md_hi"]},
                "m2": {"members": ["md_other"]},
            },
            "households": {
                "h1": {"members": ["md_hi"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["md_other"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    # Row 0 tests P1 #6 ($131,072.01 - $109 = $130,963.01 <= $130,963.01 -> True);
    # Row 1 tests P1 #9 (reformed $3,500 wins over shadowed $4,000 individual without double-deducting $100 bank interest: $3,500 - $109 = $3,391 <= $3,391 -> True).
    assert list(
        sim_r14_6.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # R14 P1 #7: sim.apply_reform abolition overrides preprocessed medicaid_ltss_countable_income_override.
    sim_r14_7 = Simulation(
        situation={
            "people": {
                "la_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["la_p"]}},
            "households": {"h": {"members": ["la_p"], "state_code": {YEAR: "LA"}}},
        }
    )
    sim_r14_7.apply_reform(
        Reform.from_dict(
            {
                "gov.abolitions.medicaid_ltss_countable_income": {
                    "2026-01-01.2026-12-31": True
                }
            },
            country_id="us",
        )
    )
    assert list(
        sim_r14_7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME"]
    assert bool(sim_r14_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R14 P1 #8: Identical-value set_input that flips companion explicit marker invalidates cached MD eligibility.
    sim_r14_8 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": True
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0,
                        "2026-07": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_300.0,
                        "2026-07": 3_300.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 150.0,
                        "2026-07": 150.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0,
                        "2026-07": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_300.0,
                        "2026-07": 3_300.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 150.0,
                        "2026-07": 150.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        }
    )
    assert list(
        sim_r14_8.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    sim_r14_8.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", PERIOD, [True, True]
    )
    assert list(
        sim_r14_8.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # (Static MD/LA/WV policy vectors migrated to YAML Cases 95-97.)


def test_batch10_round15_16_regressions():
    """Verify Batch 10 Round-15 & Round-16 sparse reform and carryover regressions."""
    from policyengine_core.variables import Variable

    # R15 P1 #12 & R14 P1 #13: Direct August care/MMMNA input on row 0 must NOT suppress
    # reformed August medicaid_ltss_cost_of_care ($3,491) or medicaid_ltss_mmmna ($3,000) on row 1.
    class _R15AugCocMmmnaReform(Reform):
        def apply(self):
            class medicaid_ltss_cost_of_care(Variable):
                def formula_2026_08_01(person, period, parameters):
                    return np.full(person.count, 3_491.0, dtype=np.float32)

            class medicaid_ltss_mmmna(Variable):
                def formula_2026_08_01(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_cost_of_care)
            self.update_variable(medicaid_ltss_mmmna)

    sim_r15_12 = Simulation(
        reform=_R15AugCocMmmnaReform,
        situation={
            "people": {
                "direct_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_400.0},
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_community_spouse_countable_income": {"2026-08": 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        "2026-08": 3_000.0
                    },
                    "medicaid_ltss_mmmna": {"2026-08": 0.0},
                },
                "reformed_coc_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                },
                "reformed_mmmna_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 6_600.0
                    },
                    "medicaid_ltss_has_community_spouse": {"2026-08": True},
                    "medicaid_ltss_community_spouse_countable_income": {"2026-08": 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        "2026-08": 3_000.0
                    },
                },
            },
            "marital_units": {
                "m0": {"members": ["direct_row"]},
                "m1": {"members": ["reformed_coc_row"]},
                "m2": {"members": ["reformed_mmmna_row"]},
            },
            "households": {
                "h0": {"members": ["direct_row"], "state_code": {YEAR: "MD"}},
                "h1": {"members": ["reformed_coc_row"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["reformed_mmmna_row"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r15_12.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True, True]

    # R15 P1 #3: Positional [] and keyword variable_name=/period= on sparse sibling dispatch.
    class _R15SibDispatchReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_600.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    v1 = person("medicaid_ltss_individual_countable_income", period, [])
                    v2 = person(
                        variable_name="medicaid_ltss_individual_countable_income",
                        period=period,
                    )
                    return np.maximum(v1, v2)

            self.update_variable(medicaid_ltss_individual_countable_income)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r15_3 = Simulation(
        reform=_R15SibDispatchReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_3.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R15 P1 #4: Mixed declarative scalar parameter arithmetic ($4,096.20 - $1,114.20 = $2,982.00 exact).
    class _R15ScalarParamArithReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            def _add_p(parameters):
                for nm, val in [
                    ("test_r15_add_p", 4_096.20),
                    ("test_r15_sub_p", 1_114.20),
                ]:
                    if nm not in parameters.gov.children:
                        parameters.gov.add_child(
                            nm, Parameter(nm, {"values": {"2026-01-01": val}})
                        )
                return parameters

            class medicaid_ltss_countable_income(Variable):
                adds = ["gov.test_r15_add_p"]
                subtracts = ["gov.test_r15_sub_p"]
                formula = None

            self.modify_parameters(_add_p)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r15_4 = Simulation(
        reform=_R15ScalarParamArithReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R15 P1 #5: Input-only carryover preserves B's Dec $3,500 into Feb when Jan has A's input and Feb has none.
    class _R15InputOnlyCarryReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                default_value = 100.0
                formula = None

            self.update_variable(medicaid_ltss_countable_income)

    sim_r15_5 = Simulation(
        reform=_R15InputOnlyCarryReform,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2026-01": 1_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2025-12": 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "LA", YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {"2025": "LA", YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_5.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]

    # R15 P1 #6: Structural neutralize_variable clears stored companion override.
    class _R15NeutralizeCiReform(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_countable_income")

    sim_r15_6 = Simulation(
        reform=_R15NeutralizeCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r15_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R15 P2 #1 + R16 P2 #1: Scalar set_input on a 2-person sim consistently raises
    # Core's length error both before and after calculation (independent of call order).
    sim_r15_p21 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_300.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        }
    )
    with pytest.raises(ValueError):
        sim_r15_p21.set_input("medicaid_ltss_cost_of_care", PERIOD, 3_300.0)
    assert list(
        sim_r15_p21.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    with pytest.raises(ValueError):
        sim_r15_p21.set_input("medicaid_ltss_cost_of_care", PERIOD, 3_300.0)

    # R16 P1 #2: Input-only carryover applies Core uprating ($2,000 Dec -> $4,000 Feb when index doubles -> MN, not SPECIAL_INCOME).
    class _InputOnlyUprateCiR16(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter, ParameterNode
            from policyengine_us.model_api import MONTH, USD, Person

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                label = "Uprated input-only countable income"
                unit = USD
                definition_period = MONTH
                uprating = "gov.test_r16_double_idx"

            def _add_p(parameters):
                if "test_r16_double_idx" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "test_r16_double_idx",
                        Parameter(
                            "test_r16_double_idx",
                            {"values": {"2025-01-01": 1.0, "2026-01-01": 2.0}},
                        ),
                    )
                return parameters

            self.modify_parameters(_add_p)
            self.replace_variable(medicaid_ltss_countable_income)

    sim_r16_2 = Simulation(
        reform=_InputOnlyUprateCiR16,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2026-01": 1_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2025-12": 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "LA", YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {"2025": "LA", YEAR: "LA"}},
            },
        },
    )
    assert (
        sim_r16_2.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()[1]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )

    # R16 P1 #3 & P2 #2: Reformed MD cost_of_care calling person("medicaid_ltss_mmmna", period, options=np.array([])) + 491
    # in a mixed batch preserves row 1's reformed $3,000 MMMNA -> $3,491 care -> True.
    class _MdCocFromMmmnaR16(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_mmmna", period, options=np.array([]))
                        + 491.0
                    )

            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r16_3 = Simulation(
        reform=_MdCocFromMmmnaR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_mmmna": {PERIOD: 2_900.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert bool(sim_r16_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R16 P1 #4: Structurally neutralizing md_medicaid_ltss_d2f_medical_expenses zeros
    # its precision residual too ($262,144.01 -> $0, leaving $3,139.01 - $20 - $109 = $3,010.01 > $3,010.00 -> False).
    class _NeutMdD2fR16(Reform):
        def apply(self):
            self.neutralize_variable("md_medicaid_ltss_d2f_medical_expenses")

    sim_r16_4 = Simulation(
        reform=_NeutMdD2fR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_139.01},
                    "md_medicaid_ltss_d2f_medical_expenses": {PERIOD: 262_144.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_010.00},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(sim_r16_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R16 P1 #5: Structurally neutralizing medicaid_ltss_countable_income ignores stored
    # companion override in RI too (both rows with $3,500 gross & $3,000 care pass MN).
    sim_r16_5 = Simulation(
        reform=_R15NeutralizeCiReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_countable_income_override": {PERIOD: 2_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert list(
        sim_r16_5.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_r16_5.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]


def test_batch10_round17_18_regressions():
    """Verify Batch 10 Round-17 & Round-18 uprating, neutralization, and multi-month ADD regressions."""
    from policyengine_core.variables import Variable

    class _R15NeutralizeCiReform(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_countable_income")

    # R17 P1 #1: Input-only uprating reform carries over & uprates even when
    # auto_carry_over_input_variables=False and source period precedes the index's
    # earliest instant (Dec $2,000 -> Jan idx 1 / Feb idx 2 -> $4,000 -> LA MN).
    class _InputOnlyUprateR17(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter
            from policyengine_us.model_api import MONTH, USD, Person, Variable

            self.auto_carry_over_input_variables = False
            if "r17_test_idx" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r17_test_idx",
                    Parameter(
                        name="gov.r17_test_idx",
                        data={"values": {"2026-01-01": 1.0, "2026-02-01": 2.0}},
                    ),
                )

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS countable income"
                definition_period = MONTH
                unit = USD
                uprating = "gov.r17_test_idx"

            self.replace_variable(medicaid_ltss_countable_income)

    sim_r17_1 = Simulation(
        reform=_InputOnlyUprateR17,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2025-12": 2_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_countable_income": {"2026-02": 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "LA", YEAR: "LA"}},
                "h2": {"members": ["b"], "state_code": {"2025": "LA", YEAR: "LA"}},
            },
        },
    )
    assert list(
        sim_r17_1.calculate(
            "medicaid_ltss_financial_pathway", "2026-02"
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]

    # R17 P1 #2 & #3: Mixed MD MMMNA via options=[ADD], membership-only options
    # container, intermediate custom variable, and bracketed parameter in adds.
    class _MemOnlyOptsR17:
        def __contains__(self, item):
            return False

    class _MdMixedIntermediateR17(Reform):
        def apply(self):
            from policyengine_core.parameters import (
                ParameterScaleBracket,
                ParameterScale,
            )
            from policyengine_us.model_api import ADD, MONTH, Person, USD, Variable

            if "r17_cost_scale" not in self.parameters.gov.children:
                scale = ParameterScale(
                    name="gov.r17_cost_scale",
                    file_path=None,
                    data={
                        "brackets": [
                            {
                                "threshold": {"2026-01-01": 0},
                                "amount": {"2026-01-01": 491.0},
                            }
                        ]
                    },
                )
                self.parameters.gov.add_child("r17_cost_scale", scale)

            class medicaid_ltss_mmmna(Variable):
                def formula(person, period, parameters):
                    return 3_000.0

            class r17_mid_mmmna(Variable):
                value_type = float
                entity = Person
                label = "R17 intermediate MMMNA"
                definition_period = MONTH
                unit = USD

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period, options=[ADD]) + (
                        0.0
                        * person(
                            "medicaid_ltss_mmmna", period, options=_MemOnlyOptsR17()
                        )
                    )

            class medicaid_ltss_cost_of_care(Variable):
                adds = ["r17_mid_mmmna", "gov.r17_cost_scale[0].amount"]
                formula = None

            self.update_variable(medicaid_ltss_mmmna)
            if "r17_mid_mmmna" not in self.variables:
                self.add_variable(r17_mid_mmmna)
            else:
                self.replace_variable(r17_mid_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r17_2 = Simulation(
        reform=_MdMixedIntermediateR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_mmmna": {PERIOD: 2_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert bool(sim_r17_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R17 P1 #4: Live RI neutralization via sim.apply_reform ignores retained direct marker.
    sim_r17_4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    sim_r17_4.set_input("medicaid_ltss_countable_income", PERIOD, [3_500.0, 3_500.0])
    sim_r17_4.apply_reform(_R15NeutralizeCiReform)
    assert list(
        sim_r17_4.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_r17_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # R17 P1 #5: Live MD cost-of-care neutralization drops precision residual ($0.01).
    class _NeutCocR17(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_cost_of_care")

    sim_r17_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 129.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 262_144.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    sim_r17_5.apply_reform(_NeutCocR17)
    assert not bool(sim_r17_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R18 P1 #1: Uprating-only reform on medicaid_ltss_cost_of_care with automatic
    # carryover disabled must still uprate July $2,000 -> August $4,000 in MD
    # ($3,600 gross - $109 PNA = $3,491 <= $4,000 -> True).
    from policyengine_us.model_api import MONTH, Person, Variable

    class _UpratingOnlyCocR18(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "r18_coc_idx" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r18_coc_idx",
                    Parameter(
                        "gov.r18_coc_idx",
                        data={
                            "values": {
                                "2026-07-01": 1.0,
                                "2026-08-01": 2.0,
                            }
                        },
                    ),
                )

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0
                uprating = "gov.r18_coc_idx"

            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_1 = Simulation(
        reform=_UpratingOnlyCocR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MD"}}},
        },
    )
    sim_r18_1.tax_benefit_system.auto_carry_over_input_variables = False
    assert bool(sim_r18_1.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])

    # R18 P1 #2a & #2b: Multi-month ADD spanning reform start on MMMNA and on a
    # custom monthly intermediate preserves computed rows ([3500, 4000] / [5500, 6000]).
    from policyengine_core import periods as pe_p18
    from policyengine_core.model_api import ADD as ADD_R18

    class _MultiMonthAddR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula_2026_02(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class r18_inter_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R18 intermediate MMMNA"
                default_value = 0

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period) + 1_000.0

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    p2m = pe_p18.Period(("month", pe_p18.instant("2026-01-01"), 2))
                    return person("medicaid_ltss_mmmna", p2m, options=[ADD_R18])

            self.update_variable(medicaid_ltss_mmmna)
            if "r18_inter_mmmna" not in self.variables:
                self.add_variable(r18_inter_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_2a = Simulation(
        reform=_MultiMonthAddR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0, "2026-02": 2_500.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 3_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 4_106.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r18_2a.calculate("is_medicaid_ltss_income_eligible", "2026-02").astype(bool)
    ) == [True, True]

    class _MultiMonthInterAddR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula_2026_02(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class r18_inter_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R18 intermediate MMMNA"
                default_value = 0

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period) + 1_000.0

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    p2m = pe_p18.Period(("month", pe_p18.instant("2026-01-01"), 2))
                    return person("r18_inter_mmmna", p2m, options=[ADD_R18])

            self.update_variable(medicaid_ltss_mmmna)
            if "r18_inter_mmmna" not in self.variables:
                self.add_variable(r18_inter_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_2b = Simulation(
        reform=_MultiMonthInterAddR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0, "2026-02": 2_500.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 5_606.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-02": 6_106.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r18_2b.calculate("is_medicaid_ltss_income_eligible", "2026-02").astype(bool)
    ) == [True, True]

    # R18 P1 #3a & #3b: Recursive intermediate respects defined_for mask (all-false
    # mask -> $0 intermediate -> $491 care -> False for $3,491 available income) AND
    # preserves bool dtype so ~person("r18_flag", period) never raises TypeError.
    class _InterDefinedForAndBoolR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class r18_all_false_flag(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R18 all-false flag"
                default_value = False

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class r18_masked_inter(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R18 masked intermediate"
                defined_for = "r18_all_false_flag"
                default_value = 0

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    flag_ok = ~person("r18_all_false_flag", period)
                    return np.where(flag_ok, 491.0, 0.0) + person(
                        "r18_masked_inter", period
                    )

            self.update_variable(medicaid_ltss_mmmna)
            if "r18_all_false_flag" not in self.variables:
                self.add_variable(r18_all_false_flag)
            if "r18_masked_inter" not in self.variables:
                self.add_variable(r18_masked_inter)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_3 = Simulation(
        reform=_InterDefinedForAndBoolR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_mmmna": {PERIOD: 2_900.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r18_3.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]

    # R18 P2 #4: Daily ADD request (2026-01-15) for monthly MMMNA raises ValueError
    # through the sparse proxy, matching native Core.
    class _DailyAddR18(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return person(
                        "medicaid_ltss_mmmna", "2026-01-15", options=[ADD_R18]
                    )

            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r18_4 = Simulation(
        reform=_DailyAddR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 2_900.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_600.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_600.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    with pytest.raises(ValueError):
        sim_r18_4.calculate("is_medicaid_ltss_income_eligible", "2026-01")
