"""Regression checks for the opt-in Medicaid LTSS financial-threshold screen:
batch 7 review rounds.

Moved verbatim from test_medicaid_ltss_financial_invariants.py, which had grown
to over an hour in one file, longer than a CI shard can safely run.
"""

import gc

import numpy as np
import pytest

from policyengine_us import Simulation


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


def test_batch7_round2_ia_mait_reform_compatibility():
    """Guard Batch 7 Round-2 P2 #1: Iowa MAIT exact ceiling honors ssi_unearned_income reforms."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Person, Variable

    class IaUnearnedReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR

                def formula(person, period, parameters):
                    return 42_000.0

            self.update_variable(ssi_unearned_income)

    sim = Simulation(
        reform=IaUnearnedReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 145_200},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 800},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert not bool(sim.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
    assert float(
        sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Round-3 P2 #1: Neutralizing pension_income must not reconstruct pension in IA MAIT ceiling.
    class NeutralizePensionReform(Reform):
        def apply(self):
            self.neutralize_variable("pension_income")

    sim_neut = Simulation(
        reform=NeutralizePensionReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 145_200},
                    "social_security_retirement": {YEAR: 42_000},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 800},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert not bool(sim_neut.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
    assert float(
        sim_neut.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    assert bool(sim_neut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Round-3 P1 #5: Ohio carry-forward on a branch invalidates August when July refusal is set later.
    oh_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-07": True,
                        "2026-08": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": True,
                        "2026-08": True,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 2_000,
                        "2026-08": 2_000,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-07": 300_000,
                        "2026-08": 300_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OH"}}},
        }
    )
    oh_branch = oh_sim.get_branch("oh_refusal_update")
    assert not bool(
        oh_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-08"
        )[0]
    )
    assert not bool(
        oh_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-08")[0]
    )
    oh_branch.set_input(
        "medicaid_ltss_community_spouse_refusal_exception", "2026-07", [True]
    )
    assert bool(
        oh_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-08"
        )[0]
    )
    assert bool(
        oh_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-08")[0]
    )

    # 3 (Round-4 P1 #5). Ohio carry-forward across year boundary (2025-12 -> 2026-01
    # branch invalidation and fresh 2025-12 -> 2026-12 without intermediate months).
    oh_yb_sim = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2025": 75, "2026": 76},
                    "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                        "2026-12": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2025-12": "NONE",
                        "2026-01": "NONE",
                        "2026-12": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-01": 1,
                        "2026-12": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2025-12": True,
                        "2026-01": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 2_000,
                        "2026-01": 2_000,
                        "2026-12": 2_000,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2025-12": 300_000,
                        "2026-01": 300_000,
                        "2026-12": 300_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {"2025": "OH", "2026": "OH"}}
            },
        }
    )
    oh_yb_branch = oh_yb_sim.get_branch("oh_dec_2025_update")
    assert not bool(
        oh_yb_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-01"
        )[0]
    )
    assert not bool(
        oh_yb_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0]
    )
    oh_yb_branch.set_input(
        "medicaid_ltss_community_spouse_refusal_exception", "2025-12", [True]
    )
    assert bool(
        oh_yb_branch.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-01"
        )[0]
    )
    assert bool(
        oh_yb_branch.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0]
    )
    oh_fresh_12mo = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {"2025": 75, "2026": 76},
                    "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-12": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2025-12": "NONE", "2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-12": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2025-12": True,
                        "2026-12": True,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 2_000,
                        "2026-12": 2_000,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2025-12": 300_000,
                        "2026-12": 300_000,
                    },
                    "medicaid_ltss_community_spouse_refusal_exception": {
                        "2025-12": True
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {"2025": "OH", "2026": "OH"}}
            },
        }
    )
    assert bool(
        oh_fresh_12mo.calculate(
            "medicaid_ltss_community_spouse_refusal_exception", "2026-12"
        )[0]
    )
    assert bool(
        oh_fresh_12mo.calculate("medicaid_ltss_csra_resource_eligible", "2026-12")[0]
    )

    # 4 (Round-4 additional P1). Iowa MAIT ceiling respects a reform returning
    # $3,500 in monthly medicaid_ltss_gross_unearned_income instead of rebuilding
    # $12,100 from annual pension inputs ($3,500 - $800 QIT = $2,700 passes).
    from policyengine_us.model_api import MONTH as PE_MONTH
    from policyengine_us.model_api import Person, Variable

    class IaMonthlyGrossUnearnedReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Reformed monthly gross unearned income"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), 3_500.0, dtype=np.float32
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ia_monthly_reform = Simulation(
        reform=IaMonthlyGrossUnearnedReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 145_200},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 800},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert not bool(
        sim_ia_monthly_reform.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0]
    )
    assert float(
        sim_ia_monthly_reform.calculate(
            "medicaid_ltss_individual_countable_income", PERIOD
        )[0]
    ) == pytest.approx(2_700.0, abs=0.01)
    assert bool(
        sim_ia_monthly_reform.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch7_round5_regressions():
    """Guard Batch 7 Round-5 P1 #3/#4 (IA MAIT parameter-backed SSI sources & IA/SC exact-cent snapshot vs reformed CSRA)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH as PE_MONTH, Person, Variable

    # 1 (Round-5 P1 #3): Parameter-backed SSI source-list reform adding $994
    # gov.ssa.ssi.amount.individual to $143,100 annual pension -> $12,007.83/mo
    # >= $12,002.50 July 2026 IA MAIT ceiling -> invalid (False).
    ia_param_src_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.unearned": {
                "2026-01-01.2100-12-31": [
                    "taxable_private_pension_income",
                    "gov.ssa.ssi.amount.individual",
                ]
            }
        },
        country_id="us",
    )
    sim_ia_param = Simulation(
        reform=ia_param_src_reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 143_100},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 10_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert bool(sim_ia_param.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
    assert not bool(
        sim_ia_param.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 2 (Round-5 P1 #4): Exact-cent snapshot ($200,000 -> baseline $100,000 CSRA)
    # must NOT override a reformed medicaid_ltss_csra = $120,000 in SC or IA
    # ($112,000 combined resources <= $122,000 -> True).
    class Csra120kReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Reformed $120,000 CSRA"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), 120_000.0, dtype=np.float32
                    )

            self.update_variable(medicaid_ltss_csra)

    for st in ("SC", "IA"):
        sim_csra_ref = Simulation(
            reform=Csra120kReform,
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
                        "medicaid_ltss_countable_resources": {PERIOD: 2_000},
                        "medicaid_ltss_community_spouse_countable_resources": {
                            PERIOD: 110_000
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        assert float(
            sim_csra_ref.calculate("medicaid_ltss_csra", PERIOD)[0]
        ) == pytest.approx(120_000.0, abs=0.01)
        assert bool(
            sim_csra_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )

    # 3 (Round-6 P1 + Round-7 P1/P2): Parameter-only reform on baseline
    # state_benefit_cost (which uses parameter-backed adds = "gov.household.state_benefit_cost")
    # adding BOTH a cross-entity TaxUnit variable (tax_unit_rental_income = $5,000)
    # and a nested parameter ($2,000) exercises _exact_annual_64's repaired adds
    # branch directly without crashing:
    # ($139,000 pension + $994 direct + $5,000 rental + $2,000 nested) / 12 = $12,249.50 >= $12,002.50 -> invalid.
    # Also test cross-entity tax_unit_rental_income alone ($140,000 + $994 + $5,000 = $145,994 -> $12,166.17 -> invalid)
    # and nested parameter alone ($141,500 + $994 + $2,000 = $144,494 -> $12,041.17 -> invalid).
    for pension_amt, sbc_adds, rental_amt in (
        (
            141_500,
            [
                "gov.hhs.medicaid.eligibility.long_term_care.financial.wa.resources.individual"
            ],
            0,
        ),
        (140_000, ["tax_unit_rental_income"], 5_000),
        (
            139_000,
            [
                "tax_unit_rental_income",
                "gov.hhs.medicaid.eligibility.long_term_care.financial.wa.resources.individual",
            ],
            5_000,
        ),
    ):

        class BaselineStateBenefitCostAddsReform(Reform):
            def apply(self):
                def modify_params(params):
                    params.gov.ssa.ssi.income.sources.unearned.update(
                        period=f"{YEAR}-01-01",
                        value=[
                            "pension_income",
                            "gov.ssa.ssi.amount.individual",
                            "state_benefit_cost",
                        ],
                    )
                    params.gov.household.state_benefit_cost.update(
                        period=f"{YEAR}-01-01",
                        value=sbc_adds,
                    )
                    return params

                self.modify_parameters(modify_params)

        sim_ia_nested = Simulation(
            reform=BaselineStateBenefitCostAddsReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: pension_amt},
                        "rental_income": {YEAR: rental_amt},
                        "medicaid_ltss_unearned_income_deposited_to_qit": {
                            PERIOD: 10_000
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "tax_units": {"tu": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
            },
        )
        assert bool(sim_ia_nested.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[0])
        assert not bool(
            sim_ia_nested.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )

    # 4 (Round-7 P2): Iowa MAIT trustee expense limit is parameterized (Iowa Code § 633C.3(2)(a)).
    ia_fee_reform = Reform.from_dict(
        {
            "gov.hhs.medicaid.eligibility.long_term_care.financial.ia.mait.trustee_expense_limit": {
                "2026-01-01.2100-12-31": 50
            }
        },
        country_id="us",
    )

    sim_ia_fee = Simulation(
        reform=ia_fee_reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 12_300},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 12_300},
                    "ia_medicaid_ltss_mait_trustee_expense": {PERIOD: 100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert float(
        sim_ia_fee.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(12_250.0, abs=0.01)


def test_batch7_round12_regressions():
    """Verify all 4 Batch 7 Round-12 P1 fixes."""
    import numpy as np

    # 1 (P1 #1a): Explicit null for medicaid_ltss_is_month_of_marital_separation
    # must NOT trigger the explicit marker (couple stays UNMODELED).
    sim_null = Simulation(
        situation={
            "people": {
                "ia_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: None},
                },
                "ia_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["ia_a", "ia_b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                }
            },
            "households": {
                "h": {"members": ["ia_a", "ia_b"], "state_code": {YEAR: "IA"}}
            },
        }
    )
    assert list(
        sim_null.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "UNMODELED",
        "UNMODELED",
    ]

    # 2 (P1 #1b): Two-spouse False-to-True axis sweep of marital separation yields
    # [SPECIAL_INCOME, SPECIAL_INCOME, UNMODELED, UNMODELED].
    sim_ax = Simulation(
        situation={
            "people": {
                "nv_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "nv_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["nv_a", "nv_b"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                }
            },
            "households": {
                "h": {"members": ["nv_a", "nv_b"], "state_code": {YEAR: "NV"}}
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_month_of_marital_separation",
                        "period": PERIOD,
                        "index": 0,
                        "min": False,
                        "max": True,
                        "count": 2,
                    },
                    {
                        "name": "medicaid_ltss_is_month_of_marital_separation",
                        "period": PERIOD,
                        "index": 1,
                        "min": False,
                        "max": True,
                        "count": 2,
                    },
                ]
            ],
        }
    )
    assert list(
        sim_ax.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "SPECIAL_INCOME",
        "SPECIAL_INCOME",
        "UNMODELED",
        "UNMODELED",
    ]

    # 3 (P1 #2 & P1 #3): set_input accepts variable_name= keyword and updating
    # separation does NOT erase explicit medicaid_ltss_assistance_unit_size input.
    sim_kw = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_assistance_unit_size": {PERIOD: 2},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_kw.set_input(variable_name="age", period=YEAR, value=np.array([75]))
    assert int(sim_kw.calculate("age", YEAR)[0]) == 75
    sim_kw.set_input(
        variable_name="medicaid_ltss_is_month_of_marital_separation",
        period=PERIOD,
        value=np.array([False]),
    )
    assert int(sim_kw.calculate("medicaid_ltss_assistance_unit_size", PERIOD)[0]) == 2

    # 4 (R13 P1 #1): Year-period separation set_input preserves explicit January input.
    sim_yr = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_assistance_unit_size": {"2026-01": 2},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_yr.set_input(
        "medicaid_ltss_is_month_of_marital_separation", YEAR, np.array([False])
    )
    assert (
        int(sim_yr.calculate("medicaid_ltss_assistance_unit_size", "2026-01")[0]) == 2
    )

    # 5 (R14 P1 #1): Deleting separation after warming pathway/threshold caches
    # invalidates marker & dependent caches, matching a fresh omitted simulation.
    nv_base_people = {
        "a": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
        "b": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
    }
    sim_del = Simulation(
        situation={
            "people": {
                "a": {
                    **nv_base_people["a"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
                "b": {
                    **nv_base_people["b"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_fresh = Simulation(
        situation={
            "people": nv_base_people,
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert list(
        sim_del.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        sim_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [True, True]
    sim_del.delete_arrays("medicaid_ltss_is_month_of_marital_separation", "2026-01")
    assert list(
        sim_del.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == list(
        sim_fresh.calculate(
            "medicaid_ltss_financial_pathway", "2026-01"
        ).decode_to_str()
    )
    assert list(
        sim_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == list(
        sim_fresh.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    )
    assert list(
        sim_del.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        sim_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [False, False]


def test_batch7_round15_regressions():
    """Guard all 5 Batch 7 Round-15 P1 fixes."""
    # P1 #1: Named-branch delete_arrays clears marker & warmed caches on that branch.
    nv_base_people = {
        "a": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
        "b": {
            "age": {YEAR: 75},
            "is_ssi_aged_blind_disabled": {YEAR: True},
            "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
            "medicaid_ltss_is_month_of_institutional_admission": {"2026-01": True},
        },
    }
    sim_root = Simulation(
        situation={
            "people": {
                "a": {
                    **nv_base_people["a"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
                "b": {
                    **nv_base_people["b"],
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-01": False},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    branch = sim_root.get_branch("ltss_r15_branch")
    assert list(
        branch.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        branch.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [True, True]
    branch.delete_arrays(
        variable="medicaid_ltss_is_month_of_marital_separation", period="2026-01"
    )
    assert list(
        branch.calculate(
            "medicaid_ltss_marital_separation_explicit_marker", "2026-01"
        ).astype(bool)
    ) == [False, False]
    assert list(
        branch.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        branch.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [False, False]

    # P1 #2: delete_arrays accepts Core's public keyword argument `variable`.
    branch.delete_arrays(variable="age", period="2026")
    assert (
        branch.get_holder("age").get_array("2026", branch_name="ltss_r15_branch")
        is None
    )

    # Round-16 P1 #1: Reformed medicaid_ltss_is_month_of_marital_separation overrides admission=False.
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import Person

    class _ReformedSepTrue(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Reformed separation month"

                def formula(person, period, parameters):
                    return np.ones(person.count, dtype=bool)

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_ref = Simulation(
        reform=_ReformedSepTrue,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-01": False
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-01": 497},
                    "medicaid_ltss_countable_resources": {"2026-01": 1_800},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-01": False
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-01": 400},
                    "medicaid_ltss_countable_resources": {"2026-01": 1_400},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert list(
        sim_ref.calculate("medicaid_ltss_financial_pathway", "2026-01").decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        sim_ref.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-01"
        ).astype(bool)
    ) == [False, False]


def test_batch7_round19_regressions():
    """Verify Batch 7 Round-19 P1 #1 (reformed gross source guard) & P1 #2 (delete_arrays invalidation)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # P1 #1: Reform replacing medicaid_ltss_gross_unearned_income with pension-only amounts ($3,100 & $12,050) must NOT apply LTCI deduction.
    class _IaPensionOnlyGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Pension-only gross unearned"

                def formula(person, period, parameters):
                    return (
                        person("taxable_private_pension_income", period.this_year)
                        / 12.0
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ref = Simulation(
        reform=_IaPensionOnlyGrossReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 37_200},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                    "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 144_600},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 12_050},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                    "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 9_000},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert list(
        sim_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    assert bool(sim_ref.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[1])

    # P1 #2: Deleting direct medicaid_ltss_gross_unearned_income on default & named branches restores annual fallback ($3,100 & $12,050 fail).
    sit_del = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_private_pension_income": {YEAR: 37_200},
                "medicaid_ltss_gross_unearned_income": {PERIOD: 3_100},
                "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_private_pension_income": {YEAR: 144_600},
                "medicaid_ltss_gross_unearned_income": {PERIOD: 12_050},
                "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                "medicaid_ltss_unearned_income_deposited_to_qit": {PERIOD: 9_000},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "IA"}}},
    }
    sim_def = Simulation(situation=sit_del)
    assert list(
        sim_def.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    sim_def.delete_arrays("medicaid_ltss_gross_unearned_income", PERIOD)
    assert list(
        sim_def.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    assert bool(sim_def.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[1])

    sim_br = Simulation(situation=sit_del)
    br = sim_br.get_branch("ia_del_br")
    assert list(
        br.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    br.delete_arrays("medicaid_ltss_gross_unearned_income", PERIOD)
    assert list(
        br.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    assert bool(br.calculate("ia_medicaid_ltss_mait_invalid", PERIOD)[1])


def test_batch7_round20_regressions():
    """Verify Batch 7 Round-20 fixes (QIT-adjusted reform LTCI gating, resource delete invalidation on default & named branches, and concurrent thread delete isolation)."""
    import threading
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P1 #1): Pension-only QIT-adjusted unearned reform ($3,100) must NOT deduct $200 LTCI.
    class _IaQitPensionReform(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_100.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_qit = Simulation(
        reform=_IaQitPensionReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_300},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200},
                    "ia_medicaid_ltss_qualifying_ltci_reimbursements": {PERIOD: 200},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "IA"}}},
        },
    )
    assert float(
        sim_qit.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0)
    assert not bool(sim_qit.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #2): Deleting warmed medicaid_ltss_individual_countable_resources invalidates
    # aggregate medicaid_ltss_countable_resources and overall eligibility on default & named branches.
    res_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                "medicaid_ltss_individual_countable_resources": {PERIOD: 3_000},
            }
        },
        "marital_units": {"m1": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "IA"}}},
    }
    sim_res = Simulation(situation=res_sit)
    assert not bool(
        sim_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_res.delete_arrays("medicaid_ltss_individual_countable_resources", PERIOD)
    assert float(
        sim_res.calculate("medicaid_ltss_countable_resources", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(
        sim_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    sim_res_b = Simulation(situation=res_sit)
    br_res = sim_res_b.get_branch("ia_res_del")
    assert not bool(
        br_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    br_res.delete_arrays("medicaid_ltss_individual_countable_resources", PERIOD)
    assert float(
        br_res.calculate("medicaid_ltss_countable_resources", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(
        br_res.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # 3 (P1 #3): Concurrent deletes forced to overlap INSIDE _invalidate_ltss_sep_dependents
    # do NOT suppress each other's invalidation (fails deterministically on a shared boolean,
    # passes deterministically on ContextVar).
    from policyengine_core.holders import Holder as _CoreHolder

    sims = [Simulation(situation=res_sit), Simulation(situation=res_sit)]
    for s in sims:
        assert not bool(
            s.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
        )
    entered_t1 = threading.Event()
    release_t1 = threading.Event()
    orig_get_known = _CoreHolder.get_known_periods
    t1_id = [None]
    results = [None, None]

    def _synced_get_known(self, *args, **kwargs):
        if threading.get_ident() == t1_id[0] and not entered_t1.is_set():
            entered_t1.set()
            release_t1.wait(timeout=5.0)
        return orig_get_known(self, *args, **kwargs)

    _CoreHolder.get_known_periods = _synced_get_known
    try:

        def _worker0():
            t1_id[0] = threading.get_ident()
            sims[0].delete_arrays(
                "medicaid_ltss_individual_countable_resources", PERIOD
            )
            results[0] = bool(
                sims[0].calculate(
                    "is_medicaid_ltss_financial_threshold_eligible", PERIOD
                )[0]
            )

        def _worker1():
            assert entered_t1.wait(timeout=5.0)
            sims[1].delete_arrays(
                "medicaid_ltss_individual_countable_resources", PERIOD
            )
            release_t1.set()
            results[1] = bool(
                sims[1].calculate(
                    "is_medicaid_ltss_financial_threshold_eligible", PERIOD
                )[0]
            )

        t0 = threading.Thread(target=_worker0)
        t1 = threading.Thread(target=_worker1)
        t0.start()
        t1.start()
        t0.join()
        t1.join()
    finally:
        _CoreHolder.get_known_periods = orig_get_known
    assert results == [True, True]


def test_batch7_round21_regressions():
    """Verify all 3 Batch 7 Round-21 P1 fixes."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import Person

    # 1 (P1 #1): Iowa spouses who separated in a prior month (explicit separation=False)
    # and simultaneously enter different facilities in July budget individually per
    # IA-25-0031 § C.1.a & 42 CFR § 435.602, while omitted separation defaults to entry-month UNMODELED.
    ia_prior_sep = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 497.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_800.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 400.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_400.0},
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "IA"}}},
        }
    )
    assert list(
        ia_prior_sep.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        ia_prior_sep.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [True, True]

    # 2 (P1 #2a): Deleting CO LTCI input invalidates co_medicaid_ltss_excluded_ltci_income.
    co_sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        }
    )
    assert bool(co_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    co_sim.delete_arrays("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    assert (
        float(co_sim.calculate("medicaid_ltss_countable_income", PERIOD)[0]) == 3_100.0
    )
    assert (
        bool(co_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )

    # 2 (P1 #2b): Deleting admission invalidates a reformed separation variable derived from admission.
    class _NvSepFromAdmReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Derived separation from admission"
                default_value = False

                def formula(person, period, parameters):
                    return person(
                        "medicaid_ltss_is_month_of_institutional_admission", period
                    )

            self.replace_variable(medicaid_ltss_is_month_of_marital_separation)

    nv_sim = Simulation(
        reform=_NvSepFromAdmReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert list(
        nv_sim.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    nv_sim.delete_arrays("medicaid_ltss_is_month_of_institutional_admission", PERIOD)
    assert list(
        nv_sim.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # 3 (P1 #3): Deleting a July IA resource input clears warmed August carry-forward caches too.
    ia_aug = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_500.0,
                        "2026-08": 1_500.0,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 3_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "IA"}}},
        }
    )
    assert (
        bool(
            ia_aug.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2026-08"
            )[0]
        )
        is False
    )
    ia_aug.delete_arrays("medicaid_ltss_individual_countable_resources", "2026-07")
    assert (
        float(ia_aug.calculate("medicaid_ltss_countable_resources", "2026-08")[0])
        == 0.0
    )
    assert (
        bool(
            ia_aug.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2026-08"
            )[0]
        )
        is True
    )


def test_batch7_round22_regressions():
    """Verify Batch 7 Round-22 & Round-23 dynamic delete_arrays and named-branch inheritance fixes.

    Static single-opt-in same-room and simultaneous-admission couple cases across IA/NV/SC
    are covered in vectorized YAML Case 37 of medicaid_ltss_financial_pathway.yaml.
    """
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"

    # P1 #1 (R23) & P1 #2 (R22): Deleting July LTCI invalidates BOTH earlier (June) and
    # later (August) same-year cached outputs plus the 2026 annual aggregate on default AND
    # named branches, without copying inherited parent inputs onto the child branch.
    class _AnnualAvgLtciReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula_2026_06_01(person, period, parameters):
                    avg_ltci = (
                        person("medicaid_ltss_long_term_care_insurance_income", "2026")
                        / 12.0
                    )
                    return 2_900.0 + avg_ltci

            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_ann = Simulation(
        reform=_AnnualAvgLtciReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-06": "NONE",
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": 120.0,
                        "2026-07": 2_400.0,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "IA"}}},
        },
    )
    # Warm June & August on default (June $120 + Jul-Dec $2,400 carry-forward = $14,520/12 = $1,210 -> $4,110 -> False).
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(sim_ann.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            4_110.0,
        )
        assert (
            bool(
                sim_ann.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0]
            )
            is False
        )

    # Create named branch inheriting June ($120) and overriding July ($2,400 -> $1,200).
    child = sim_ann.get_branch("child_ltci")
    child.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [1_200.0]
    )
    # Warm June & August on child (June $120 + Jul-Dec $1,200 = $7,320/12 = $610 -> $3,510 -> False).
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(child.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            3_510.0,
        )
        assert (
            bool(child.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0])
            is False
        )
    # Delete July on child: June & August must invalidate (Jun-Dec $120 carry = $840/12 = $70 -> $2,970 -> True),
    # and inherited June ($120) must NOT be copied as an override onto child_ltci!
    child.delete_arrays("medicaid_ltss_long_term_care_insurance_income", "2026-07")
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(child.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            2_970.0,
        )
        assert (
            bool(child.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0])
            is True
        )
    # Updating child's private inherited ("default") June value ($120 -> $240) must
    # NOT be shadowed by a spuriously copied "child_ltci" override (Jun-Dec $240 = $1,680/12 = $140 -> $3,040 -> False)!
    child_h = child.get_holder("medicaid_ltss_long_term_care_insurance_income")
    child_h.set_input("2026-06", [240.0], branch_name="default")
    assert np.isclose(
        float(
            child.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
                0
            ]
        ),
        240.0,
    )
    child.drop_computed_arrays()
    assert np.isclose(
        float(
            child.calculate("medicaid_ltss_individual_countable_income", "2026-06")[0]
        ),
        3_040.0,
    )
    assert (
        bool(
            child.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-06")[
                0
            ]
        )
        is False
    )

    # Also verify default-branch July delete invalidates both June and August ($4,110 -> $2,970 -> True).
    sim_ann.delete_arrays("medicaid_ltss_long_term_care_insurance_income", "2026-07")
    for m in ("2026-06", "2026-08"):
        assert np.isclose(
            float(sim_ann.calculate("medicaid_ltss_individual_countable_income", m)[0]),
            2_970.0,
        )
        assert (
            bool(
                sim_ann.calculate("is_medicaid_ltss_financial_threshold_eligible", m)[0]
            )
            is True
        )


def test_batch7_round24_regressions():
    """Verify Batch 7 Round-24 fixes (ETERNITY lifetime invalidation, sparse marital-separation direct calculation, and single delete_arrays sweep)."""
    import policyengine_us.system as pe_sys

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Dated (2027-07) delete and set_input of lifetime ETERNITY input
    # medicaid_ltss_received_disability_payments_before_age_65 invalidates July 2026 DE eligibility.
    sim_de_life = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_455.0},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 400.0},
                    "medicaid_ltss_received_disability_payments_before_age_65": {
                        "ETERNITY": True
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "DE"}}},
        }
    )
    # With IRWE ($400): (5455 - 85 - 400) / 2 = $2,485 <= $2,485 (250% SSI DE limit) -> True!
    assert np.isclose(
        float(sim_de_life.calculate("medicaid_ltss_countable_income", PERIOD)[0]),
        2_485.0,
    )
    assert (
        bool(sim_de_life.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )
    # Delete via dated 2027-07 period -> must invalidate 2026-07 ($2,685 -> False)!
    sim_de_life.delete_arrays(
        "medicaid_ltss_received_disability_payments_before_age_65", "2027-07"
    )
    assert np.isclose(
        float(sim_de_life.calculate("medicaid_ltss_countable_income", PERIOD)[0]),
        2_685.0,
    )
    assert (
        bool(sim_de_life.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    # Re-set via dated 2027-07 period -> must invalidate 2026-07 back to $2,485 -> True!
    sim_de_life.set_input(
        "medicaid_ltss_received_disability_payments_before_age_65", "2027-07", [True]
    )
    assert np.isclose(
        float(sim_de_life.calculate("medicaid_ltss_countable_income", PERIOD)[0]),
        2_485.0,
    )
    assert (
        bool(sim_de_life.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )

    # P2 #4: Direct calculation of medicaid_ltss_is_month_of_marital_separation restores
    # admission-month fallback for omitted couples in mixed batches and returns read-only array.
    sim_sep = Simulation(
        situation={
            "people": {
                "exp_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "exp_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "omit_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "omit_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_a", "exp_b"]},
                "m2": {"members": ["omit_a", "omit_b"]},
            },
            "households": {
                "h1": {"members": ["exp_a", "exp_b"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["omit_a", "omit_b"], "state_code": {YEAR: "NV"}},
            },
        }
    )
    sep_arr = sim_sep.calculate("medicaid_ltss_is_month_of_marital_separation", PERIOD)
    assert list(sep_arr.astype(bool)) == [False, False, True, True]
    assert sep_arr.flags.writeable is False

    # P2 #5: Simulation.delete_arrays runs the LTSS invalidation sweep exactly ONCE.
    calls = []
    orig_inv = pe_sys._invalidate_ltss_sep_dependents

    def _counting_inv(*args, **kwargs):
        calls.append(1)
        return orig_inv(*args, **kwargs)

    pe_sys._invalidate_ltss_sep_dependents = _counting_inv
    try:
        sim_sep.delete_arrays("medicaid_ltss_is_month_of_marital_separation", PERIOD)
    finally:
        pe_sys._invalidate_ltss_sep_dependents = orig_inv
    assert len(calls) == 1


def test_batch7_round25_regressions():
    """Verify all 5 Batch 7 Round-25 P2 fixes (shadowed disk inputs, Core set_input sparse marker, defined_for reform, annual December abolition)."""
    from policyengine_core.data_storage import OnDiskStorage
    from policyengine_core.periods import period as pe_period
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations import Simulation as CoreSim
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-06"

    # P2 #1: Disk user input shadowed by derived memory value survives unrelated LTSS delete_arrays on default & named branches.
    sim_disk = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 240.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        }
    )
    ltci_h = sim_disk.get_holder("medicaid_ltss_long_term_care_insurance_income")
    p_jun = pe_period(PERIOD)

    # Create an in-memory-backed OnDiskStorage holding the user input $240, shadowed by a derived memory entry.
    class _MemOnDisk(OnDiskStorage):
        def __init__(self):
            self._store = {}
            self._files = {}
            self._derived = set()
            self._sequence_numbers = {}

        def has(self, p, branch_name="default"):
            return (branch_name, str(p)) in self._store

        def is_derived(self, p, branch_name="default"):
            return (branch_name, str(p)) in self._derived

        def get(self, p, branch_name="default"):
            return self._store.get((branch_name, str(p)))

        def put(self, value, p, branch_name="default", derived=False):
            key = (branch_name, str(p))
            fkey = f"{branch_name}_{p}"
            self._store[key] = np.asarray(value).copy()
            self._files[fkey] = "mem"
            if derived:
                self._derived.add(key)
            else:
                self._derived.discard(key)

        def delete(self, p=None, branch_name="default"):
            if p is None:
                for k in [k for k in list(self._store) if k[0] == branch_name]:
                    self._store.pop(k, None)
                    self._files.pop(f"{k[0]}_{k[1]}", None)
                    self._derived.discard(k)
            else:
                key = (branch_name, str(p))
                self._store.pop(key, None)
                self._files.pop(f"{branch_name}_{p}", None)
                self._derived.discard(key)

        def get_known_periods(self, branch_name="default"):
            return [pe_period(ps) for bn, ps in self._store if bn == branch_name]

        def get_known_branch_periods(self):
            return [(bn, pe_period(ps)) for bn, ps in self._store]

    fake_disk = _MemOnDisk()
    fake_disk.put(np.array([240.0], dtype=np.float32), p_jun, "default", derived=False)
    ltci_h._disk_storage = fake_disk
    ltci_h._memory_storage.put(
        np.array([0.0], dtype=np.float32), p_jun, "default", derived=True
    )
    sim_disk.delete_arrays("medicaid_ltss_waiver", PERIOD)
    assert float(
        sim_disk.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(240.0)

    # P2 #3: CoreSimulation.set_input clears stale sparse marital-separation marker.
    sim_set = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "p3": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "p4": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        PERIOD: False
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p1", "p2"]},
                "m2": {"members": ["p3", "p4"]},
            },
            "households": {
                "h1": {"members": ["p1", "p2"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["p3", "p4"], "state_code": {YEAR: "NV"}},
            },
        }
    )
    assert list(
        sim_set.calculate(
            "medicaid_ltss_is_month_of_marital_separation", PERIOD
        ).astype(bool)
    ) == [False, False, True, False]
    CoreSim.set_input(
        sim_set,
        "medicaid_ltss_is_month_of_marital_separation",
        PERIOD,
        [True, True, False, True],
    )
    assert list(
        sim_set.calculate(
            "medicaid_ltss_is_month_of_marital_separation", PERIOD
        ).astype(bool)
    ) == [True, True, False, True]

    # P2 #4: Metadata-only `defined_for` reform on marital separation is honored.
    class _SepDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                defined_for = "is_ssi_aged_blind_disabled"

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_df = Simulation(
        reform=_SepDefinedForReform,
        situation={
            "people": {
                "exp_row": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "masked_omit": {
                    "age": {YEAR: 40},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_row"]},
                "m2": {"members": ["masked_omit"]},
            },
            "households": {
                "h1": {"members": ["exp_row"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["masked_omit"], "state_code": {YEAR: "NV"}},
            },
        },
    )
    assert list(
        sim_df.calculate("medicaid_ltss_is_month_of_marital_separation", PERIOD).astype(
            bool
        )
    ) == [False, False]

    # P2 #5: Annual calculation honors December abolition without reapplying January fallback.
    class _DecAbolReform(Reform):
        def apply(self):
            self.parameters.gov.abolitions.medicaid_ltss_is_month_of_marital_separation.update(
                start="2026-12-01", value=True
            )

    sim_ab = Simulation(
        reform=_DecAbolReform,
        situation={
            "people": {
                "exp_row": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-12": False},
                },
                "omit_row": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_row"]},
                "m2": {"members": ["omit_row"]},
            },
            "households": {
                "h1": {"members": ["exp_row"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["omit_row"], "state_code": {YEAR: "NV"}},
            },
        },
    )
    assert list(
        sim_ab.calculate(
            "medicaid_ltss_is_month_of_marital_separation", "2026-12"
        ).astype(bool)
    ) == [False, False]
    assert list(
        sim_ab.calculate("medicaid_ltss_is_month_of_marital_separation", YEAR).astype(
            bool
        )
    ) == [False, False]


def test_batch7_round26_regressions():
    """Verify all 4 Batch 7 Round-26 code fixes (shadowed disk cache provenance & raw memory cache un-shadowing, counterfactual branch late separation marker retention, defined_for + future end sparse fallback, and pathway honoring marital-separation abolition)."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1a & #1b: Shadowed disk raw cache is not promoted into user input, and raw memory cache does not keep hiding genuine disk user input.
    class _MemDiskStorage:
        def __init__(self):
            self._data = {}
            self._derived = {}
            self._files = {}
            self._sequence_numbers = {}

        def put(
            self,
            value,
            period,
            branch_name="default",
            derived=False,
            sequence_number=None,
        ):
            self._data[(branch_name, period)] = value.copy()
            self._derived[(branch_name, period)] = bool(derived)
            self._files[f"{branch_name}_{period}"] = True
            if sequence_number is not None:
                self._sequence_numbers[(branch_name, period)] = sequence_number

        def get(self, period, branch_name="default"):
            return self._data.get((branch_name, period))

        def has(self, period, branch_name="default"):
            return (branch_name, period) in self._data

        def is_derived(self, period, branch_name="default"):
            return self._derived.get((branch_name, period), False)

        def delete(self, period=None, branch_name="default"):
            for k in list(self._data.keys()):
                if k[0] == branch_name and (
                    period is None
                    or (k[1].start >= period.start and k[1].stop <= period.stop)
                ):
                    self._data.pop(k, None)
                    self._derived.pop(k, None)
                    self._files.pop(f"{k[0]}_{k[1]}", None)

        def get_known_periods(self, branch_name="default"):
            return [k[1] for k in self._data.keys() if k[0] == branch_name]

        def get_known_branch_periods(self):
            return list(self._data.keys())

        def _forget_dropped_keys(self):
            pass

    # 1a: Shadowed disk raw cache (NOT in _user_input_keys) stays non-input on default & named branches.
    sim_prov = Simulation(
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
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    h_p = sim_prov.get_holder("medicaid_ltss_special_income_limit")
    h_p._disk_storage = _MemDiskStorage()
    h_p._disk_storage.put(
        np.array([1234.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_p._memory_storage.put(
        np.array([2982.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=True,
    )
    sim_prov.delete_arrays("medicaid_ltss_waiver", PERIOD)
    uik_after = getattr(sim_prov, "_user_input_keys", set())
    assert (
        "medicaid_ltss_special_income_limit",
        "default",
        pe_p.period(PERIOD),
    ) not in uik_after
    assert float(h_p.get_array(pe_p.period(PERIOD))[0]) == 1234.0

    # 1b: Genuine disk user input shadowed by a raw memory cache is un-shadowed on cleanup.
    sim_unsh = Simulation(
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
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    h_u = sim_unsh.get_holder("medicaid_ltss_special_income_limit")
    h_u._disk_storage = _MemDiskStorage()
    sim_unsh.set_input("medicaid_ltss_special_income_limit", PERIOD, [2500.0])
    # Move genuine user input to disk and put a raw memory cache over it.
    h_u._disk_storage.put(
        np.array([2500.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    h_u._user_input_storage = {("default", PERIOD): (pe_p.period(PERIOD), {"disk"})}
    h_u._memory_storage.put(
        np.array([9999.0], dtype=np.float32),
        pe_p.period(PERIOD),
        "default",
        derived=False,
    )
    sim_unsh.delete_arrays("medicaid_ltss_waiver", PERIOD)
    assert float(h_u.get_array(pe_p.period(PERIOD))[0]) == 2500.0

    # P2 #2: Late set_input separation marker survives counterfactual branch cleanup (NV couple stays SPECIAL_INCOME).
    sim_cf = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_cf.set_input(
        "medicaid_ltss_is_month_of_marital_separation", PERIOD, [False, False]
    )
    assert "medicaid_ltss_marital_separation_explicit_marker" in getattr(
        sim_cf, "input_variables", []
    )
    br_cf = sim_cf.get_branch("cf_nv_sep")
    # Simulate branch cleanup deleting variables outside input_variables.
    in_vars = set(getattr(br_cf, "input_variables", []))
    for vn in (
        "medicaid_ltss_marital_separation_explicit_marker",
        "medicaid_ltss_financial_pathway",
    ):
        if vn not in in_vars:
            br_cf.delete_arrays(vn)
    assert (
        br_cf.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # P2 #3a & #3b: defined_for + future end preserve valid sparse fallback.
    class _DefForAndFutureEndReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(Variable):
                defined_for = "is_blind"
                end = "2026-12-31"

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_df = Simulation(
        reform=_DefForAndFutureEndReform,
        situation={
            "people": {
                "exp_false": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                    "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
                },
                "omit_def_true": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "omit_def_false": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["exp_false"]},
                "m2": {"members": ["omit_def_true"]},
                "m3": {"members": ["omit_def_false"]},
            },
            "households": {
                "h1": {"members": ["exp_false"], "state_code": {YEAR: "NV"}},
                "h2": {"members": ["omit_def_true"], "state_code": {YEAR: "NV"}},
                "h3": {"members": ["omit_def_false"], "state_code": {YEAR: "NV"}},
            },
        },
    )
    assert list(
        sim_df.calculate("medicaid_ltss_is_month_of_marital_separation", PERIOD).astype(
            bool
        )
    ) == [False, True, False]

    # P2 #4: Financial pathway honors December abolition of marital separation flag for jointly admitted NV couple.
    class _NvDecAbolReform(Reform):
        def apply(self):
            self.parameters.gov.abolitions.medicaid_ltss_is_month_of_marital_separation.update(
                start="2026-12-01", value=True
            )

    sim_pw_ab = Simulation(
        reform=_NvDecAbolReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {
                        "2026-12": True
                    },
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert (
        sim_pw_ab.calculate(
            "medicaid_ltss_financial_pathway", "2026-12"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )


def test_batch7_round27_regressions():
    """Verify all 6 Batch 7 Round-27 P2 fixes (branch replay snapshot & cross-branch disk un-shadowing, plain CoreSimulation counterfactual separation preservation, mixed defined_for direct-input precedence, expired separation carry-forward suppression, and O(1) non-LTSS counterfactual speed)."""
    import numpy as np
    from policyengine_core import periods as pe_periods
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation import Simulation as CoreSimulation
    from policyengine_us.system import system as _us_system
    from policyengine_us.variables.household.marginal_tax_rate_helpers import (
        apply_perturbation,
        prepare_perturbation,
    )

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Named-branch cleanup uses the branch's own replay snapshot (a post-branch
    # parent write cannot promote a child's raw disk cache), and un-shadows a genuine
    # inherited parent disk user input hidden by a child raw memory cache.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_br.calculate("medicaid_ltss_financial_pathway", PERIOD)
    child = sim_br.get_branch("named_child")
    # Write on live parent AFTER branching must NOT promote a raw cache on child.
    p_obj = pe_periods.period(PERIOD)
    var_test = "medicaid_ltss_reported_gross_unearned_income"
    sim_br.set_input(var_test, PERIOD, [2_500.0])
    ch_h = child.get_holder(var_test)
    # Create a mock disk storage with a genuine inherited default-branch disk user input
    # shadowed by a raw non-user-input memory cache on child.
    orig_disk = ch_h._disk_storage
    orig_mem = ch_h._memory_storage

    class _MockStorage:
        def __init__(self, initial=None):
            self._d = dict(initial or {})
            self._der = set()
            self._inputs = {}
            self._files = {f"{b}_{p}": True for b, p in self._d}
            self._derived = set()

        def _forget_dropped_keys(self):
            pass

        def mark_derived_except(self, kept):
            pass

        def drop_computed(self, since=None):
            return 0

        def inputs_since(self, since=None):
            return []

        def delete_non_inputs(self, *args, **kwargs):
            return 0

        def has(self, p, b="default"):
            return (b, p) in self._d

        def is_derived(self, p, b="default"):
            return (b, p) in self._der

        def get(self, p, b="default"):
            return self._d.get((b, p))

        def put(self, val, p, b="default", derived=False, sequence_number=None):
            self._d[(b, p)] = val
            self._files[f"{b}_{p}"] = True
            if derived:
                self._der.add((b, p))
            else:
                self._der.discard((b, p))

        def delete(self, p=None, b="default"):
            for k in list(self._d):
                if k[0] == b and (p is None or k[1] == p):
                    self._d.pop(k, None)
                    self._der.discard(k)
                    self._files.pop(f"{k[0]}_{k[1]}", None)

        def get_known_branch_periods(self):
            return list(self._d.keys())

        def get_known_periods(self, b="default"):
            return [p for sb, p in self._d if sb == b]

    disk_st = _MockStorage({("default", p_obj): np.array([2_000.0], dtype=np.float32)})
    ch_h._disk_storage = disk_st
    ch_h._memory_storage.delete(p_obj, "default")
    ch_h._memory_storage.put(
        np.array([9_999.0], dtype=np.float32),
        p_obj,
        "named_child",
        derived=False,
    )
    ch_h._record_input_storage(p_obj, "default", "disk", is_input=True)
    try:
        # Trigger invalidation on child: child's raw memory cache shadows parent's
        # genuine disk input (recorded in child's replay snapshot at default) and must
        # be cleared without being promoted to a user input.
        child.set_input("medicaid_ltss_is_month_of_marital_separation", PERIOD, [False])
        assert not ch_h._memory_storage.has(p_obj, "named_child")
        assert disk_st.has(p_obj, "default")
    finally:
        ch_h._disk_storage = orig_disk
        ch_h._memory_storage = orig_mem

    # P2 #2: Counterfactual cleanup on a plain CoreSimulation preserves late separation inputs.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    core_sim = SimulationBuilder().build_from_dict(
        _us_system,
        {
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    core_sim.set_input(
        "medicaid_ltss_is_month_of_marital_separation", PERIOD, [False, False]
    )
    assert (
        core_sim.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    pert = prepare_perturbation(core_sim, YEAR, {})
    cf_br = core_sim.get_branch("cf_plain_core")
    apply_perturbation(cf_br, YEAR, pert)
    assert (
        cf_br.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # P2 #3: Adding an unrelated person who omits the separation flag does NOT change
    # an explicitly supplied Nevada couple's result under `defined_for`.
    class _DefForSepReform(Reform):
        def apply(self):
            self.update_variable(
                type(
                    "medicaid_ltss_is_month_of_marital_separation",
                    (
                        _us_system.variables[
                            "medicaid_ltss_is_month_of_marital_separation"
                        ].__class__,
                    ),
                    {"defined_for": "is_blind"},
                )
            )

    def _run_nv_def_for(include_omitted_row):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_marital_separation": {PERIOD: True},
            },
            "b": {
                "age": {YEAR: 73},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_marital_separation": {PERIOD: True},
            },
        }
        mus = {"m1": {"members": ["a", "b"]}}
        hhs = {"h1": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}}
        if include_omitted_row:
            people["c"] = {
                "age": {YEAR: 70},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
            }
            mus["m2"] = {"members": ["c"]}
            hhs["h2"] = {"members": ["c"], "state_code": {YEAR: "NV"}}
        s = Simulation(
            reform=_DefForSepReform,
            situation={"people": people, "marital_units": mus, "households": hhs},
        )
        return s.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]

    assert _run_nv_def_for(False) == "UNMODELED"
    assert _run_nv_def_for(True) == "UNMODELED"

    # P2 #4: An expired separation flag (`end="2026-06-30"`) with a June-only True input
    # does NOT carry forward into July to force UNMODELED, and using update_variable
    # keeps the shared baseline variable object isolated.
    class _EndSepReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(
                _us_system.variables[
                    "medicaid_ltss_is_month_of_marital_separation"
                ].__class__
            ):
                end = "2026-06-30"

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    sim_exp = Simulation(
        reform=_EndSepReform,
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
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-06": True},
                },
                "b": {
                    "age": {YEAR: 73},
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
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-06": True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        },
    )
    assert (
        sim_exp.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    # Confirm baseline variable was NOT mutated by _EndSepReform (fresh unreformed NV couple in July stays UNMODELED).
    sim_base_nv = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-07": True},
                },
                "b": {
                    "age": {YEAR: 73},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_is_month_of_marital_separation": {"2026-07": True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert (
        sim_base_nv.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "UNMODELED"
    )

    # P2 #1 (disk-spill tier): A raw non-user-input cache spilled to child's disk storage
    # shadowing an inherited parent disk user input is also removed on cleanup.
    sim_br2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    sim_br2.calculate("medicaid_ltss_financial_pathway", PERIOD)
    child2 = sim_br2.get_branch("named_child_disk")
    ch2_h = child2.get_holder(var_test)
    orig_d2 = ch2_h._disk_storage
    orig_m2 = ch2_h._memory_storage
    disk_st2 = _MockStorage(
        {
            ("default", p_obj): np.array([2_000.0], dtype=np.float32),
            ("named_child_disk", p_obj): np.array([9_999.0], dtype=np.float32),
        }
    )
    ch2_h._disk_storage = disk_st2
    ch2_h._memory_storage.delete(p_obj, "default")
    ch2_h._memory_storage.delete(p_obj, "named_child_disk")
    ch2_h._record_input_storage(p_obj, "default", "disk", is_input=True)
    try:
        child2.set_input(
            "medicaid_ltss_is_month_of_marital_separation", PERIOD, [False]
        )
        assert not disk_st2.has(p_obj, "named_child_disk")
        assert disk_st2.has(p_obj, "default")
    finally:
        ch2_h._disk_storage = orig_d2
        ch2_h._memory_storage = orig_m2

    # R29 P2 #1: default_value=True-only reform (baseline formula still active) keeps
    # Nevada couple results independent of unrelated households supplying explicit False.
    class _DefaultTrueSepReform(Reform):
        def apply(self):
            class medicaid_ltss_is_month_of_marital_separation(
                _us_system.variables[
                    "medicaid_ltss_is_month_of_marital_separation"
                ].__class__
            ):
                default_value = True

            self.update_variable(medicaid_ltss_is_month_of_marital_separation)

    def _run_nv_default_true(include_unrelated):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: False},
            },
            "b": {
                "age": {YEAR: 73},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: False},
            },
        }
        mus = {"m": {"members": ["a", "b"]}}
        hhs = {"h": {"members": ["a", "b"], "state_code": {YEAR: "NV"}}}
        if include_unrelated:
            people["u"] = {
                "age": {YEAR: 70},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_is_month_of_marital_separation": {PERIOD: False},
            }
            mus["mu"] = {"members": ["u"]}
            hhs["hu"] = {"members": ["u"], "state_code": {YEAR: "NV"}}
        s = Simulation(
            reform=_DefaultTrueSepReform,
            situation={"people": people, "marital_units": mus, "households": hhs},
        )
        return list(
            s.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[:2]
        )

    assert _run_nv_default_true(False) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert _run_nv_default_true(True) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R29 P2 #2: Restored simulation missing _ltss_ever_computed/_ltss_has_any_input flags
    # still invalidates cached LTSS outputs when a July source input is deleted.
    sim_rest = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 70.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert float(
        sim_rest.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(70.0)
    del sim_rest._ltss_ever_computed
    del sim_rest._ltss_has_any_input
    sim_rest.delete_arrays("medicaid_ltss_reported_gross_unearned_income", PERIOD)
    assert float(
        sim_rest.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0)

    # R30/31 P2 #1: Retrieving an existing branch via get_branch() from an inactive parent
    # (parent has NO LTSS inputs and has never computed LTSS, so parent._ltss_has_any_input
    # and parent._ltss_ever_computed are both False) preserves the branch's LTSS tracking
    # flags so subsequent delete_arrays invalidates cache instead of leaving stale $70.
    sim_br_par = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NV"}}},
        }
    )
    assert not getattr(sim_br_par, "_ltss_has_any_input", False)
    assert not getattr(sim_br_par, "_ltss_ever_computed", False)
    br_cached = sim_br_par.get_branch("existing_ltss")
    br_cached.set_input("medicaid_ltss_setting", PERIOD, ["INSTITUTIONAL"])
    br_cached.set_input("medicaid_ltss_waiver", PERIOD, ["NONE"])
    br_cached.set_input("medicaid_ltss_non_delaware_assistance_unit_size", PERIOD, [1])
    br_cached.set_input("medicaid_ltss_reported_gross_unearned_income", PERIOD, [70.0])
    assert float(
        br_cached.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(70.0)
    # Re-retrieve existing branch from inactive parent (both parent flags remain False).
    br_again = sim_br_par.get_branch("existing_ltss")
    assert br_again is br_cached
    assert getattr(br_again, "_ltss_has_any_input", False)
    assert getattr(br_again, "_ltss_ever_computed", False)
    br_again.delete_arrays("medicaid_ltss_reported_gross_unearned_income", PERIOD)
    assert float(
        br_again.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0)

    # R32 P2 #1: Inferred marital units (when marital_units is omitted) must NOT pair a
    # 45-year-old parent with an infant supplying monthly_age=0 (and omitting age) as spouses;
    # both NV and SC must keep the infant UNMODELED and ineligible.
    for st in ("NV", "SC"):
        sim_inf_mu = Simulation(
            situation={
                "people": {
                    "parent": {
                        "age": {YEAR: 45},
                    },
                    "infant": {
                        "monthly_age": {PERIOD: 0},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {"members": ["parent", "infant"], "state_code": {YEAR: st}}
                },
            }
        )
        assert (
            sim_inf_mu.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[1]
            == "UNMODELED"
        )
        assert not bool(
            sim_inf_mu.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[1]
        )

    # R32 P2 #2: NumPy integer axis index (np.int64(0)) on monthly_age via Core
    # SimulationBuilder sets the explicit monthly_age marker so an explicit 0-age
    # NV row stays UNMODELED instead of falling back to default annual age=40.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    sim_np_idx = SimulationBuilder().build_from_entities(
        _us_system,
        {
            "people": {
                "infant": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_month_of_institutional_admission": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["infant"]}},
            "households": {"h": {"members": ["infant"], "state_code": {YEAR: "NV"}}},
            "axes": [
                [
                    {
                        "name": "monthly_age",
                        "index": np.int64(0),
                        "min": 0,
                        "max": 2,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        },
    )
    assert (
        sim_np_idx.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        sim_np_idx.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # R33 P2 #1 & #2: All five monthly_age / axis marital-unit inference edge cases
    # (married-family branch with axis, axis overwriting direct monthly_age in same
    # period, descending axis min=18 max=0, cross-year parent 2025 age + 2026-07
    # infant monthly_age, and numeric string monthly_age="0") keep NV & SC infants
    # UNMODELED / False rather than inferring an adult spouse.
    for st in ("NV", "SC"):
        # (a) Married-family branch with monthly_age axis
        sim_fam_ax = Simulation(
            situation={
                "people": {
                    "parent": {"age": {YEAR: 45}},
                    "infant": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "families": {
                    "f": {"members": ["parent", "infant"], "is_married": {YEAR: True}}
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {"members": ["parent", "infant"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 0,
                            "max": 18,
                            "count": 2,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        assert (
            sim_fam_ax.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[1]
            == "UNMODELED"
        )
        assert not bool(
            sim_fam_ax.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[1]
        )

        # (b) Axis overwriting direct monthly_age=40 in same period + descending axis (18 -> 0)
        sim_desc_ov = Simulation(
            situation={
                "people": {
                    "parent": {"age": {YEAR: 45}},
                    "infant": {
                        "monthly_age": {PERIOD: 40},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {"members": ["parent", "infant"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 18,
                            "max": 0,
                            "count": 2,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        # Cell 1 (person index 3) has monthly_age=0 (descending end).
        assert (
            sim_desc_ov.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[3]
            == "UNMODELED"
        )
        assert not bool(
            sim_desc_ov.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[3]
        )

        # (c) Cross-year parent age: {2025: 45} + infant monthly_age: {2026-07: "0"}
        sim_xy_str = Simulation(
            situation={
                "people": {
                    "parent": {"age": {"2025": 45}},
                    "infant": {
                        "monthly_age": {PERIOD: "0"},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    },
                },
                "tax_units": {"tu": {"members": ["parent", "infant"]}},
                "households": {
                    "hh": {
                        "members": ["parent", "infant"],
                        "state_code": {"2025": st, YEAR: st},
                    }
                },
            }
        )
        assert (
            sim_xy_str.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[1]
            == "UNMODELED"
        )
        assert not bool(
            sim_xy_str.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[1]
        )


def test_batch7_round34_regressions():
    """Verify Batch 7 Round-34 fixes (tuple axes & index=None explicit marker, count=1 axis ignoring max, overwritten earlier minor axis, swept adult age-order reversal ambiguity, null is_child / expression '1 - 1' / annual age=18 with monthly_age=17.9, and NV/SC Jan-1 birthday December attainment month)."""
    YEAR = "2026"
    PERIOD = "2026-07"

    for st in ("NV", "SC"):
        # P2 #2: Tuple axes and index=None set explicit monthly_age marker so age=0 stays UNMODELED.
        sim_tup = Simulation(
            situation={
                "people": {
                    "infant": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            PERIOD: True
                        },
                    }
                },
                "marital_units": {"m": {"members": ["infant"]}},
                "households": {"h": {"members": ["infant"], "state_code": {YEAR: st}}},
                "axes": (
                    (
                        {
                            "name": "monthly_age",
                            "index": None,
                            "min": 0,
                            "max": 1,
                            "count": 2,
                            "period": PERIOD,
                        },
                    ),
                ),
            }
        )
        assert (
            sim_tup.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
            == "UNMODELED"
        )
        assert not bool(
            sim_tup.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
                0
            ]
        )

        # P2 #3a: One-point axis (count=1, min=38, max=0) stores only 38 -> valid couple preserved.
        sim_c1 = Simulation(
            situation={
                "people": {
                    "spouse_a": {"age": {YEAR: 42}},
                    "spouse_b": {},
                },
                "families": {
                    "f": {
                        "members": ["spouse_a", "spouse_b"],
                        "is_married": {YEAR: True},
                    }
                },
                "tax_units": {"tu": {"members": ["spouse_a", "spouse_b"]}},
                "households": {
                    "h": {"members": ["spouse_a", "spouse_b"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 38,
                            "max": 0,
                            "count": 1,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        assert int(sim_c1.populations["marital_unit"].count) == 1

        # P2 #3b: Later axis overwrites earlier minor axis -> valid couple preserved.
        sim_ov = Simulation(
            situation={
                "people": {
                    "spouse_a": {"age": {YEAR: 42}},
                    "spouse_b": {},
                },
                "families": {
                    "f": {
                        "members": ["spouse_a", "spouse_b"],
                        "is_married": {YEAR: True},
                    }
                },
                "tax_units": {"tu": {"members": ["spouse_a", "spouse_b"]}},
                "households": {
                    "h": {"members": ["spouse_a", "spouse_b"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 0,
                            "max": 5,
                            "count": 2,
                            "period": PERIOD,
                        },
                        {
                            "name": "monthly_age",
                            "index": 1,
                            "min": 38,
                            "max": 40,
                            "count": 2,
                            "period": PERIOD,
                        },
                    ]
                ],
            }
        )
        # 2 cells x 1 marital unit per cell = 2 marital units (not 4 singletons).
        assert int(sim_ov.populations["marital_unit"].count) == 2

        # P2 #3c: Swept adult changes age order among 3 adults -> ambiguous, no pinned spouse.
        sim_swap = Simulation(
            situation={
                "people": {
                    "a": {"age": {YEAR: 50}},
                    "b": {"age": {YEAR: 40}},
                    "c": {},
                },
                "tax_units": {"tu": {"members": ["a", "b", "c"]}},
                "households": {
                    "h": {"members": ["a", "b", "c"], "state_code": {YEAR: st}}
                },
                "axes": [
                    [
                        {
                            "name": "monthly_age",
                            "index": 2,
                            "min": 30,
                            "max": 45,
                            "count": 2,
                            "period": PERIOD,
                        }
                    ]
                ],
            }
        )
        # 2 cells x 3 singletons = 6 marital units.
        assert int(sim_swap.populations["marital_unit"].count) == 6

        # P2 #4: Null is_child, expression "1 - 1", and annual age=18 + monthly_age=17.9
        # all recognize minority and prevent false spouse pairing in married families.
        for child_inputs in (
            {"is_child": {YEAR: None}, "monthly_age": {PERIOD: 0}},
            {"monthly_age": {PERIOD: "1 - 1"}},
            {"age": {YEAR: 18}, "monthly_age": {PERIOD: 17.9}},
        ):
            sim_min = Simulation(
                situation={
                    "people": {
                        "parent": {"age": {YEAR: 45}},
                        "child": {
                            **child_inputs,
                            "is_ssi_aged_blind_disabled": {YEAR: True},
                            "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                            "medicaid_ltss_waiver": {PERIOD: "NONE"},
                            "medicaid_ltss_non_delaware_assistance_unit_size": {
                                PERIOD: 1
                            },
                            "medicaid_ltss_is_month_of_institutional_admission": {
                                PERIOD: True
                            },
                        },
                    },
                    "families": {
                        "f": {
                            "members": ["parent", "child"],
                            "is_married": {YEAR: True},
                        }
                    },
                    "tax_units": {"tu": {"members": ["parent", "child"]}},
                    "households": {
                        "h": {"members": ["parent", "child"], "state_code": {YEAR: st}}
                    },
                }
            )
            assert (
                sim_min.calculate(
                    "medicaid_ltss_financial_pathway", PERIOD
                ).decode_to_str()[1]
                == "UNMODELED"
            )
            assert not bool(
                sim_min.calculate(
                    "is_medicaid_ltss_financial_threshold_eligible", PERIOD
                )[1]
            )

        # P2 #5: Unmarried applicant born Jan 1, 2009 attains age 18 on Dec 31, 2026
        # (20 CFR 416.120(c)(4); SSA POMS SI 01310.115): Dec 2026 is still the attainment
        # month -> UNMODELED / False; Jan 2027 clears deeming -> SPECIAL_INCOME / True;
        # born Jan 1, 2008 in Dec 2026 cleared a year earlier -> SPECIAL_INCOME / True.
        sim_dec = Simulation(
            situation={
                "people": {
                    "jan1_2009": {
                        "birth_year": {YEAR: 2009},
                        "social_security_birth_month": {YEAR: 1},
                        "social_security_birth_day": {YEAR: 1},
                        "monthly_age": {"2026-12": 18, "2027-01": 18},
                        "is_ssi_aged_blind_disabled": {YEAR: True, "2027": True},
                        "medicaid_ltss_setting": {
                            "2026-12": "INSTITUTIONAL",
                            "2027-01": "INSTITUTIONAL",
                        },
                        "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1,
                            "2027-01": 1,
                        },
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            "2026-12": True,
                            "2027-01": True,
                        },
                    },
                    "jan1_2008": {
                        "birth_year": {YEAR: 2008},
                        "social_security_birth_month": {YEAR: 1},
                        "social_security_birth_day": {YEAR: 1},
                        "monthly_age": {"2026-12": 18},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2026-12": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1
                        },
                        "medicaid_ltss_is_month_of_institutional_admission": {
                            "2026-12": True
                        },
                    },
                },
                "marital_units": {
                    "m1": {"members": ["jan1_2009"]},
                    "m2": {"members": ["jan1_2008"]},
                },
                "households": {
                    "h1": {
                        "members": ["jan1_2009"],
                        "state_code": {YEAR: st, "2027": st},
                    },
                    "h2": {"members": ["jan1_2008"], "state_code": {YEAR: st}},
                },
            }
        )
        assert list(
            sim_dec.calculate(
                "medicaid_ltss_financial_pathway", "2026-12"
            ).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME"]
        assert list(
            sim_dec.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2026-12"
            ).astype(bool)
        ) == [False, True]
        assert (
            sim_dec.calculate(
                "medicaid_ltss_financial_pathway", "2027-01"
            ).decode_to_str()[0]
            == "SPECIAL_INCOME"
        )
        assert bool(
            sim_dec.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", "2027-01"
            )[0]
        )
