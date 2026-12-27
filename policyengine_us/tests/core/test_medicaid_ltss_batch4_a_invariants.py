"""Regression checks for the opt-in Medicaid LTSS financial-threshold screen:
Arizona and review rounds 10-44.

Moved verbatim from test_medicaid_ltss_financial_invariants.py, which had grown
to over an hour in one file, longer than a CI shard can safely run.
"""

import gc

import numpy as np
import pytest

from policyengine_core.reforms import Reform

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


def test_arizona_annual_fallback_respects_neutralized_and_reformed_variables():
    """Arizona's float64 annual-leaf summation must not bypass Core reforms
    that neutralize an additive composite variable or replace its formula."""
    from policyengine_us.model_api import Variable

    situation = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_pension_income": {YEAR: 36_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
    }

    class NeutralizePension(Reform):
        def apply(self):
            self.neutralize_variable("pension_income")

    class ZeroPensionFormula(Reform):
        def apply(self):
            class pension_income(Variable):
                def formula(person, period, parameters):
                    return 0

            self.update_variable(pension_income)

    class ZeroMonthlyQitUnearned(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    return 0

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    for reform_cls in (NeutralizePension, ZeroPensionFormula, ZeroMonthlyQitUnearned):
        sim = _batch4_sim(reform=reform_cls, situation=situation)
        assert (
            float(sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
            == 0.0
        )
        assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_arizona_respects_abolition_defined_for_and_unincluded_annual_interest():
    """Verify Round-10 Arizona reform and interest-inclusion invariants:
    1) Abolishing or restricting defined_for on monthly QIT-adjusted unearned
       income returns $0 rather than falling back to annual pension.
    2) Removing interest_income from SSI unearned sources or directly overriding
       monthly gross unearned income does not deduct unincluded annual interest.
    """
    from policyengine_us.model_api import Variable

    pension_situation = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_pension_income": {YEAR: 36_000},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
    }

    class AbolishMonthlyQitUnearned(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                end = "2025-12-31"

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    class DefinedForOnlyTN(Reform):
        def apply(self):
            class is_tn_only(Variable):
                value_type = bool
                entity = system.entities_by_singular()["person"]
                label = "Is TN only"
                definition_period = "month"

                def formula(person, period, parameters):
                    state = person.household("state_code", period)
                    return state == state.possible_values.TN

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                defined_for = "is_tn_only"

            if self.get_variable(is_tn_only.__name__) is None:
                self.add_variable(is_tn_only)
            else:
                self.update_variable(is_tn_only)
            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    for reform_cls in (AbolishMonthlyQitUnearned, DefinedForOnlyTN):
        sim = _batch4_sim(reform=reform_cls, situation=pension_situation)
        assert (
            float(sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0])
            == 0.0
        )
        assert bool(sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Remove interest_income from SSI unearned sources -> $36k pension + $240
    # annual interest must yield $3,000 (not $2,980) -> ineligible.
    sources = [
        s
        for s in system.parameters.gov.ssa.ssi.income.sources.unearned(f"{YEAR}-01-01")
        if s != "interest_income"
    ]
    no_int_reform = Reform.from_dict(
        {"gov.ssa.ssi.income.sources.unearned": {f"{YEAR}-01-01": sources}},
        country_id="us",
    )
    int_situation = {
        "people": {
            "p": {
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_pension_income": {YEAR: 36_000},
                "taxable_interest_income": {YEAR: 240},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
    }
    sim_no_int = _batch4_sim(reform=no_int_reform, situation=int_situation)
    assert float(
        sim_no_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_no_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_arizona_future_end_date_abolition_param_ssi_reform_dividends_and_rental_loss():
    """Verify Batch 4 Round-11 edge cases: future end date does not suppress AZ
    interest exclusion early; gov.abolitions parameter is respected; reformed
    ssi_unearned_income does not deduct unincluded interest; ordinary_dividend_income
    in unearned sources is excluded; and rental losses do not offset pensions."""
    from policyengine_us.model_api import Variable

    # 1. Future end date (2026-12-31) must NOT suppress AZ interest exclusion in 2026-07.
    import datetime

    class _FutureEndAzR11(Reform):
        def apply(self):
            self.get_variable(
                "medicaid_ltss_qit_adjusted_unearned_income"
            ).end = datetime.date(2026, 12, 31)

    sim_future = _batch4_sim(
        reform=_FutureEndAzR11,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_future.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_future.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2. gov.abolitions.medicaid_ltss_qit_adjusted_unearned_income = True -> $0 -> passes.
    abol_reform = Reform.from_dict(
        {
            "gov.abolitions.medicaid_ltss_qit_adjusted_unearned_income": {
                f"{YEAR}-01-01": True
            }
        },
        country_id="us",
    )
    sim_abol = _batch4_sim(
        reform=abol_reform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_abol.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert bool(sim_abol.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 3. Pension-only ssi_unearned_income reform must NOT subtract separate annual interest.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Pension only SSI unearned"

        def formula(person, period, parameters):
            return person("pension_income", period)

    class PensionOnlyReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_ssi_ref = _batch4_sim(
        reform=PensionOnlyReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_ssi_ref.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        sim_ssi_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 4. Swapping dividend_income -> ordinary_dividend_income still excludes AZ dividends.
    swapped_sources = [
        "ordinary_dividend_income" if s == "dividend_income" else s
        for s in system.parameters.gov.ssa.ssi.income.sources.unearned(f"{YEAR}-01-01")
    ]
    swap_reform = Reform.from_dict(
        {"gov.ssa.ssi.income.sources.unearned": {f"{YEAR}-01-01": swapped_sources}},
        country_id="us",
    )
    sim_swap = _batch4_sim(
        reform=swap_reform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "qualified_dividend_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_swap.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_swap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round12_regressions():
    """Guard non-YAML Batch 4 Round-12 findings (named-branch SIL invalidation and adds reform)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1. Named-branch SIL override invalidates AZ cached budget.
    az_branch_base = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_900},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    assert float(
        az_branch_base.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0, abs=0.01)
    az_b = az_branch_base.get_branch("higher_sil")
    az_b.set_input("medicaid_ltss_special_income_limit", PERIOD, [3_050.0])
    assert float(
        az_b.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(az_b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2. AZ retains interest exclusion when ssi_unearned_income.adds explicitly includes interest_income.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Pension and interest SSI unearned"
        adds = ["pension_income", "interest_income"]

    class PensionAndInterestAddsReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_adds = _batch4_sim(
        reform=PensionAndInterestAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_adds.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_adds.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round13_regressions():
    """Guard non-YAML Batch 4 Round-13 findings (named-branch SIL & cross-entity adds reform)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P2 #2). AZ named-branch SIL override invalidates cache even with TX and DE in same simulation.
    mixed = _batch4_sim(
        situation={
            "people": {
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 2_900},
                },
                "tx": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "de": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                },
            },
            "marital_units": {
                "m1": {"members": ["az"]},
                "m2": {"members": ["tx"]},
                "m3": {"members": ["de"]},
            },
            "households": {
                "h1": {"members": ["az"], "state_code": {YEAR: "AZ"}},
                "h2": {"members": ["tx"], "state_code": {YEAR: "TX"}},
                "h3": {"members": ["de"], "state_code": {YEAR: "DE"}},
            },
        }
    )
    assert float(
        mixed.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_100.0, abs=0.01)
    mb = mixed.get_branch("az_sil_override")
    mb.set_input(
        "medicaid_ltss_special_income_limit", PERIOD, [3_050.0, 2_982.0, 2_485.0]
    )
    assert float(
        mb.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert bool(mb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P2 #3). AZ ssi_unearned_income.adds with cross-entity tax_unit_rental_income does not crash.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Cross-entity adds SSI unearned"
        adds = ["pension_income", "interest_income", "tax_unit_rental_income"]

    class CrossEntityAddsReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    sim_ce = _batch4_sim(
        reform=CrossEntityAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_ce.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_ce.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch4_round14_regressions():
    """Guard all 5 Batch 4 Round-14 P2 findings."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable

    # 1 (P2). Mixed TX + AZ simulation works with parameter path in gov.ssa.ssi.income.sources.earned.
    ep_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.earned": {
                f"{YEAR}-01-01": [
                    "employment_income",
                    "self_employment_income",
                    "gov.ssa.ssi.amount.individual",
                ]
            }
        },
        country_id="us",
    )
    mixed_ep = _batch4_sim(
        reform=ep_reform,
        situation={
            "people": {
                "tx": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["tx"]}, "m2": {"members": ["az"]}},
            "households": {
                "h1": {"members": ["tx"], "state_code": {YEAR: "TX"}},
                "h2": {"members": ["az"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    np.testing.assert_allclose(
        mixed_ep.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [994.0 / 12.0, 994.0 / 12.0],
        atol=0.02,
    )

    # 2 (P2). AZ cross-entity ssi_unearned_income.adds floors rental loss at 0 and preserves exact $2,982.
    class ssi_unearned_income(Variable):
        value_type = float
        entity = system.variables["ssi_unearned_income"].entity
        definition_period = system.variables["ssi_unearned_income"].definition_period
        label = "Cross-entity adds SSI unearned"
        adds = ["pension_income", "interest_income", "tax_unit_rental_income"]

    class CrossEntityAddsReform(Reform):
        def apply(self):
            self.update_variable(ssi_unearned_income)

    az_ce = _batch4_sim(
        reform=CrossEntityAddsReform,
        situation={
            "people": {
                "loss_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                    "rental_income": {YEAR: -1_200},
                },
                "exact_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 20_784},
                    "taxable_interest_income": {YEAR: 40_000.01},
                    "rental_income": {YEAR: 15_000},
                },
            },
            "tax_units": {
                "t_loss": {"members": ["loss_p"]},
                "t_exact": {"members": ["exact_p"]},
            },
            "marital_units": {
                "m_loss": {"members": ["loss_p"]},
                "m_exact": {"members": ["exact_p"]},
            },
            "households": {
                "h_loss": {"members": ["loss_p"], "state_code": {YEAR: "AZ"}},
                "h_exact": {"members": ["exact_p"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    np.testing.assert_allclose(
        az_ce.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [3_000.0, 2_982.0],
        atol=0.01,
    )
    assert list(az_ce.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        False,
        True,
    ]


def test_batch4_round15_regressions():
    """Guard non-YAML Batch 4 Round-15..17 reform findings."""
    from policyengine_core.errors import ParameterNotFoundError
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Person, Variable

    # 1 (P2 #1). AZ unearned adds reform with parameter path preserves per-source zero flooring.
    class AzUnearnedParamAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "taxable_interest_income",
                    "tax_unit_rental_income",
                    "gov.ssa.ssi.amount.individual",
                ]

            self.update_variable(ssi_unearned_income)

    az_u_param = _batch4_sim(
        reform=AzUnearnedParamAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_006},
                    "taxable_interest_income": {YEAR: 240},
                    "rental_income": {YEAR: -1_200},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "tax_units": {"t": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_u_param.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(az_u_param.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_u_param

    # 3 (P2 #2). AZ cross-entity group sum preserves float64 cents across tax-unit members.
    class AzCrossEntityAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "tax_unit_rental_income",
                ]

            self.update_variable(ssi_unearned_income)

    az_tu_cents = _batch4_sim(
        reform=AzCrossEntityAddsReform,
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 20_784},
                    "rental_income": {YEAR: 70_000.02},
                },
                "p2": {
                    "rental_income": {YEAR: -55_000.02},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "tax_units": {"t": {"members": ["p1", "p2"]}},
            "households": {"h": {"members": ["p1", "p2"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_tu_cents.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=1e-4)
    assert bool(az_tu_cents.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_tu_cents

    # 4 (Round-17 P2 #6). TX and AZ explicitly reported monthly income work when annual SSI unearned list is genuinely retired (without neutralizing ssi_unearned_income).
    class RetireSsiUnearnedReform(Reform):
        def apply(self):
            def modify_params(params):
                params.gov.ssa.ssi.income.sources.children.pop("unearned", None)
                if hasattr(params.gov.ssa.ssi.income.sources, "unearned"):
                    delattr(params.gov.ssa.ssi.income.sources, "unearned")
                return params

            self.modify_parameters(modify_params)

    tx_az_reported = _batch4_sim(
        reform=RetireSsiUnearnedReform,
        situation={
            "people": {
                "p_tx": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                },
                "p_az": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000},
                },
            },
            "marital_units": {
                "m_tx": {"members": ["p_tx"]},
                "m_az": {"members": ["p_az"]},
            },
            "households": {
                "h_tx": {"members": ["p_tx"], "state_code": {YEAR: "TX"}},
                "h_az": {"members": ["p_az"], "state_code": {YEAR: "AZ"}},
            },
        },
    )
    with pytest.raises(ParameterNotFoundError):
        _ = tx_az_reported.tax_benefit_system.parameters(
            f"{YEAR}-01-01"
        ).gov.ssa.ssi.income.sources.unearned
    np.testing.assert_allclose(
        tx_az_reported.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_000.0, 2_000.0],
        atol=0.01,
    )
    assert list(
        tx_az_reported.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ) == [
        True,
        True,
    ]
    del tx_az_reported

    # 5 (Round-16 P2 #5). Cross-entity group-to-group adds (hud_gross_rent: household -> spm_unit) uses Core's allocation.
    class HudGrossRentReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["hud_gross_rent"]

            self.update_variable(ssi_unearned_income)

    hud_sim = _batch4_sim(
        reform=HudGrossRentReform,
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "p2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "spm_units": {"s1": {"members": ["p1"]}, "s2": {"members": ["p2"]}},
            "households": {
                "h": {
                    "members": ["p1", "p2"],
                    "state_code": {YEAR: "AZ"},
                    "hud_utility_allowance": {YEAR: 48_000},
                }
            },
        },
    )
    np.testing.assert_allclose(
        hud_sim.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_000.0, 2_000.0],
        atol=0.01,
    )
    assert list(hud_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    del hud_sim

    # 6 (Round-17 P2 #5). AZ alternate parameter-backed adds list and nested additive wrapper both preserve interest exclusion.
    class ParamBackedAddsReform(Reform):
        def apply(self):
            def modify_params(params):
                alt_param = Parameter(
                    "custom_az_unearned",
                    data={
                        "values": {
                            f"{YEAR}-01-01": [
                                "taxable_private_pension_income",
                                "custom_az_investment_income",
                            ]
                        }
                    },
                )
                if (
                    "custom_az_unearned"
                    not in params.gov.ssa.ssi.income.sources.children
                ):
                    params.gov.ssa.ssi.income.sources.add_child(
                        "custom_az_unearned", alt_param
                    )
                return params

            self.modify_parameters(modify_params)

            class custom_az_investment_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "Custom AZ investment income"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = "gov.ssa.ssi.income.sources.custom_az_unearned"

            if self.get_variable("custom_az_investment_income") is None:
                self.add_variable(custom_az_investment_income)
            else:
                self.update_variable(custom_az_investment_income)
            self.update_variable(ssi_unearned_income)

    az_param_list = _batch4_sim(
        reform=ParamBackedAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_param_list.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(az_param_list.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_param_list

    # 7 (Round-18 P2 #3a). Overriding nested wrapper to 0 must not deduct unincluded interest ($36k pension -> $3,000 fails).
    az_override_wrapper = _batch4_sim(
        reform=ParamBackedAddsReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                    "custom_az_investment_income": {YEAR: 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_override_wrapper.calculate(
            "medicaid_ltss_individual_countable_income", PERIOD
        )[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        az_override_wrapper.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del az_override_wrapper

    # 8 (Round-18 P2 #3b). Shared TaxUnit wrapper projects group-summed interest onto applicant ($35,760 pension + $1,200 spouse interest -> $2,980 passes).
    from policyengine_us.entities import TaxUnit

    class TaxUnitWrapperReform(Reform):
        def apply(self):
            class custom_tu_investment_income(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "Custom tax-unit investment income"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "custom_tu_investment_income"]

            if self.get_variable("custom_tu_investment_income") is None:
                self.add_variable(custom_tu_investment_income)
            else:
                self.update_variable(custom_tu_investment_income)
            self.update_variable(ssi_unearned_income)

    az_tu_sim = _batch4_sim(
        reform=TaxUnitWrapperReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                },
                "b": {
                    "taxable_interest_income": {YEAR: 1_200},
                },
            },
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_tu_sim.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(az_tu_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del az_tu_sim

    # 9 (Round-18 P2 #4). Retiring legacy gov.ssa.ssi.income.sources.unearned with alternate custom_az_unearned works for annual income without ParameterNotFoundError.
    class RetireLegacyUnearnedParamAnnualReform(Reform):
        def apply(self):
            def modify_params(params):
                alt_param = Parameter(
                    "custom_az_unearned_only",
                    data={
                        "values": {
                            f"{YEAR}-01-01": [
                                "taxable_private_pension_income",
                                "taxable_interest_income",
                            ]
                        }
                    },
                )
                if (
                    "custom_az_unearned_only"
                    not in params.gov.ssa.ssi.income.sources.children
                ):
                    params.gov.ssa.ssi.income.sources.add_child(
                        "custom_az_unearned_only", alt_param
                    )
                params.gov.ssa.ssi.income.sources.children.pop("unearned", None)
                return params

            self.modify_parameters(modify_params)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = "gov.ssa.ssi.income.sources.custom_az_unearned_only"

            self.update_variable(ssi_unearned_income)

    az_retired_annual = _batch4_sim(
        reform=RetireLegacyUnearnedParamAnnualReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        az_retired_annual.calculate(
            "medicaid_ltss_individual_countable_income", PERIOD
        )[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(
        az_retired_annual.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch4_round19_az_reform_regressions():
    """Guard Round-19 AZ nested-adds traversal, per-person alias, and Core-matched defined_for (P2 #3, #4, #5)."""
    from policyengine_core.reforms import Reform
    from policyengine_us.entities import TaxUnit
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Person, Variable

    # 1 (P2 #3). Two wrappers both adding interest_income with complementary defined_for masks both pass at $2,980.
    class TwoInterestWrappersReform(Reform):
        def apply(self):
            class az_wrap_flag_a(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ wrapper A flag"
                default_value = False

            class az_wrap_flag_b(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ wrapper B flag"
                default_value = False

            class az_int_wrap_a(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ interest wrapper A"
                defined_for = "az_wrap_flag_a"
                adds = ["interest_income"]

            class az_int_wrap_b(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ interest wrapper B"
                defined_for = "az_wrap_flag_b"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "az_int_wrap_a",
                    "az_int_wrap_b",
                ]

            for cls in (az_wrap_flag_a, az_wrap_flag_b, az_int_wrap_a, az_int_wrap_b):
                if self.get_variable(cls.__name__) is None:
                    self.add_variable(cls)
                else:
                    self.update_variable(cls)
            self.update_variable(ssi_unearned_income)

    sim_two = _batch4_sim(
        reform=TwoInterestWrappersReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_wrap_flag_a": {YEAR: True},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_wrap_flag_b": {YEAR: True},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    np.testing.assert_allclose(
        sim_two.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_980.0, 2_980.0],
        atol=0.01,
    )
    assert list(sim_two.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    del sim_two

    # 2 (P2 #4). Per-person alias selection: wrapper A adds interest_income, wrapper B adds taxable_interest_income -> both $2,980 pass.
    class PerPersonAliasReform(Reform):
        def apply(self):
            class az_alias_flag_a(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias flag A"
                default_value = False

            class az_alias_flag_b(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias flag B"
                default_value = False

            class az_alias_wrap_a(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias wrapper A"
                defined_for = "az_alias_flag_a"
                adds = ["interest_income"]

            class az_alias_wrap_b(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ alias wrapper B"
                defined_for = "az_alias_flag_b"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "az_alias_wrap_a",
                    "az_alias_wrap_b",
                ]

            for cls in (
                az_alias_flag_a,
                az_alias_flag_b,
                az_alias_wrap_a,
                az_alias_wrap_b,
            ):
                if self.get_variable(cls.__name__) is None:
                    self.add_variable(cls)
                else:
                    self.update_variable(cls)
            self.update_variable(ssi_unearned_income)

    sim_alias = _batch4_sim(
        reform=PerPersonAliasReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_alias_flag_a": {YEAR: True},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                    "az_alias_flag_b": {YEAR: True},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    np.testing.assert_allclose(
        sim_alias.calculate("medicaid_ltss_individual_countable_income", PERIOD),
        [2_980.0, 2_980.0],
        atol=0.01,
    )
    assert list(sim_alias.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    del sim_alias

    # 3 (P2 #5a). Negative numeric defined_for (-$1) evaluates False per Core > 0 -> $3,000 fails.
    class NegativeDefinedForReform(Reform):
        def apply(self):
            class az_neg_df_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ negative defined_for wrapper"
                defined_for = "self_employment_income"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_neg_df_wrap"]

            if self.get_variable("az_neg_df_wrap") is None:
                self.add_variable(az_neg_df_wrap)
            else:
                self.update_variable(az_neg_df_wrap)
            self.update_variable(ssi_unearned_income)

    sim_neg = _batch4_sim(
        reform=NegativeDefinedForReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 240},
                    "self_employment_income": {YEAR: -1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_neg.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_neg.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_neg

    # 4 (P2 #5b). TaxUnit wrapper with defined_for="is_tax_unit_head" active when other member is head -> $2,980 passes.
    class TaxUnitHeadDefinedForReform(Reform):
        def apply(self):
            class az_tu_head_wrap(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "AZ TaxUnit head wrapper"
                defined_for = "is_tax_unit_head"
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_tu_head_wrap"]

            if self.get_variable("az_tu_head_wrap") is None:
                self.add_variable(az_tu_head_wrap)
            else:
                self.update_variable(az_tu_head_wrap)
            self.update_variable(ssi_unearned_income)

    sim_tu_head = _batch4_sim(
        reform=TaxUnitHeadDefinedForReform,
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "is_tax_unit_head": {YEAR: False},
                },
                "b": {
                    "taxable_interest_income": {YEAR: 1_200},
                    "is_tax_unit_head": {YEAR: True},
                },
            },
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_tu_head.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_tu_head.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_tu_head

    # 5 (Round-20 P2 #5). Monthly reform wrapper active only in January deducts 1/12 ($20/mo), not $240/mo.
    from policyengine_us.model_api import MONTH as PE_MONTH

    class MonthlyJanInterestWrapperReform(Reform):
        def apply(self):
            class is_jan_flag(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "January active flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class az_jan_interest_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "AZ January-only interest wrapper"
                defined_for = "is_jan_flag"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_jan_interest_wrap"]

            for v in (is_jan_flag, az_jan_interest_wrap):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_jan = _batch4_sim(
        reform=MonthlyJanInterestWrapperReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 2_880},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_jan.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_jan.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_jan

    # 6 (Round-20 P1 #7). Unrelated AZ household's Feb 2027 timing flag must not overwrite NM Dec 2026 CSRA ($162,660).
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    nm_iso_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": True,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-03": 400_000,
                },
                "medicaid_ltss_individual_countable_resources": {
                    "2026-12": 2_000,
                    "2027-03": 165_000,
                },
                "medicaid_ltss_csra_resources_awaiting_transfer": {"2027-03": 165_000},
            },
            "az_other": {
                "is_ssi_aged_blind_disabled": {"2027": True},
                "medicaid_ltss_setting": {"2027-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2027-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2027-02": 1},
                "medicaid_ltss_has_community_spouse": {"2027-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2027-02": False
                },
            },
        },
        "marital_units": {
            "m_nm": {"members": ["nm_p"]},
            "m_az": {"members": ["az_other"]},
        },
        "households": {
            "h_nm": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}},
            "h_az": {"members": ["az_other"], "state_code": {"2027": "AZ"}},
        },
    }
    for sim_nm_iso in (
        _batch4_sim(situation=nm_iso_sit),
        SimulationBuilder().build_from_entities(system, nm_iso_sit),
    ):
        assert float(
            sim_nm_iso.calculate("medicaid_ltss_csra", "2027-03")[0]
        ) == pytest.approx(162_660, abs=0.01)
        assert not bool(
            sim_nm_iso.calculate("medicaid_ltss_csra_resource_eligible", "2027-03")[0]
        )

    # 7 (Round-21 P2 #5). Nested January-only monthly reform wrappers intersect active months (1/12 = $20/mo, not 1/144).
    class NestedMonthlyJanInterestWrapperReform(Reform):
        def apply(self):
            class is_jan_outer(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Outer January flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class is_jan_inner(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Inner January flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class az_inner_jan_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Inner January interest wrapper"
                defined_for = "is_jan_inner"
                adds = ["taxable_interest_income"]

            class az_outer_jan_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Outer January interest wrapper"
                defined_for = "is_jan_outer"
                adds = ["az_inner_jan_wrap"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_outer_jan_wrap"]

            for v in (
                is_jan_outer,
                is_jan_inner,
                az_inner_jan_wrap,
                az_outer_jan_wrap,
            ):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_nested_jan = _batch4_sim(
        reform=NestedMonthlyJanInterestWrapperReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_784},
                    "taxable_interest_income": {YEAR: 2_880},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_nested_jan.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.01)
    assert bool(sim_nested_jan.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_nested_jan

    # 8 (Round-21 P1 #7). NM CSRA preservation across named branch, axes expansion,
    # and SimulationBuilder with unrelated earlier AZ timing flag.
    nm_branch_base = _batch4_sim(
        situation={
            "people": {
                "nm_p": {
                    "age": {"2026": 75, "2027": 76},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-03": 400_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["nm_p"]}},
            "households": {
                "h": {"members": ["nm_p"], "state_fips": {"2026": 35, "2027": 35}}
            },
        }
    )
    nm_branch = nm_branch_base.get_branch("nm_dec_init")
    del nm_branch_base
    nm_branch.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True]
    )
    assert float(
        nm_branch.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(162_660, abs=0.01)
    del nm_branch

    nm_axes_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": True,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-03": 400_000,
                },
            }
        },
        "marital_units": {"m": {"members": ["nm_p"]}},
        "households": {
            "h": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}}
        },
        "axes": [[{"name": "age", "min": 70, "max": 72, "count": 3, "period": "2027"}]],
    }
    sim_axes = _batch4_sim(situation=nm_axes_sit)
    np.testing.assert_allclose(
        sim_axes.calculate("medicaid_ltss_csra", "2027-03"),
        [162_660, 162_660, 162_660],
        atol=0.01,
    )
    del sim_axes

    nm_sb_jan2027_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-01": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2026-12": "NONE",
                    "2027-01": "NONE",
                    "2027-03": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-01": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-01": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2027-01": True,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-01": 400_000,
                    "2027-03": 400_000,
                },
            },
            "az_other": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-12": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                "medicaid_ltss_has_community_spouse": {"2026-12": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": False,
                },
            },
        },
        "marital_units": {
            "m_nm": {"members": ["nm_p"]},
            "m_az": {"members": ["az_other"]},
        },
        "households": {
            "h_nm": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}},
            "h_az": {
                "members": ["az_other"],
                "state_code": {"2026": "AZ", "2027": "AZ"},
            },
        },
    }
    for sim_nm_2027 in (
        _batch4_sim(situation=nm_sb_jan2027_sit),
        SimulationBuilder().build_from_entities(system, nm_sb_jan2027_sit),
    ):
        assert float(
            sim_nm_2027.calculate("medicaid_ltss_csra", "2027-03")[0]
        ) == pytest.approx(168_720, abs=0.01)


def test_batch4_round22_regressions():
    """Guard all 6 Batch 4 Round-22 findings (nested branch, timing axes, cache invalidation, AZ wrappers)."""
    from policyengine_core.periods import MONTH as PE_MONTH, YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person, TaxUnit

    # 1a, 1c (Round-22 P1 #1a/#1c): Cache invalidation when adding absent Dec 2026
    # determination on a branch + nested child branch inheriting parent branch's Dec 2026 True.
    nm_base = _batch4_sim(
        situation={
            "people": {
                "nm_p": {
                    "age": {"2026": 75, "2027": 76},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-03": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-03": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-03": 400_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["nm_p"]}},
            "households": {
                "h": {"members": ["nm_p"], "state_fips": {"2026": 35, "2027": 35}}
            },
        }
    )
    # Warm the cache first BEFORE setting absent 2026-12 on branch.
    assert float(
        nm_base.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(168_720, abs=0.01)
    b_parent = nm_base.get_branch("parent_dec")
    del nm_base
    assert float(
        b_parent.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(168_720, abs=0.01)
    b_parent.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True]
    )
    assert float(
        b_parent.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(162_660, abs=0.01)
    # Nested child branch inherits parent branch's 2026-12=True determination.
    b_child = b_parent.get_branch("child_inherits_dec")
    del b_parent
    assert float(
        b_child.calculate("medicaid_ltss_csra", "2027-03")[0]
    ) == pytest.approx(162_660, abs=0.01)
    del b_child

    # 1b (Round-22 P1 #1b): Axes sweeping Dec 2026 timing flag from False -> True.
    nm_timing_axes_sit = {
        "people": {
            "nm_p": {
                "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                "medicaid_ltss_setting": {
                    "2026-12": "INSTITUTIONAL",
                    "2027-03": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-12": 1,
                    "2027-03": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2026-12": True,
                    "2027-03": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-12": False,
                    "2027-03": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-12": 400_000,
                    "2027-03": 400_000,
                },
            }
        },
        "marital_units": {"m": {"members": ["nm_p"]}},
        "households": {
            "h": {"members": ["nm_p"], "state_code": {"2026": "NM", "2027": "NM"}}
        },
        "axes": [
            [
                {
                    "name": "medicaid_ltss_is_initial_eligibility_determination",
                    "min": 0,
                    "max": 1,
                    "count": 2,
                    "period": "2026-12",
                }
            ]
        ],
    }
    sim_timing_axes = _batch4_sim(situation=nm_timing_axes_sit)
    np.testing.assert_allclose(
        sim_timing_axes.calculate("medicaid_ltss_csra", "2027-03"),
        [168_720, 162_660],
        atol=0.01,
    )
    del sim_timing_axes

    # 2 (Round-22 P2 #2): AZ inner January wrapper set directly to 0 at 2026-01
    # must NOT subtract taxable_interest_income ($3,000 stays ineligible).
    class AzJanDirectInputReform(Reform):
        def apply(self):
            class az_inner_jan_direct(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Inner January interest wrapper"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_inner_jan_direct"]

            if self.get_variable("az_inner_jan_direct") is None:
                self.add_variable(az_inner_jan_direct)
            else:
                self.update_variable(az_inner_jan_direct)
            self.update_variable(ssi_unearned_income)

    sim_az_direct = _batch4_sim(
        reform=AzJanDirectInputReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 2_880},
                    "az_inner_jan_direct": {"2026-01": 0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_direct.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(
        sim_az_direct.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_direct

    # 3 (Round-22 P2 #3): AZ January interest_income wrapper + July
    # taxable_interest_income wrapper must exclude BOTH paths ($2,982 eligible).
    class AzDualInterestPathsReform(Reform):
        def apply(self):
            class is_jan_p(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "January mask"

                def formula(person, period, parameters):
                    return np.full(person.count, period.start.month == 1, dtype=bool)

            class is_jul_p(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "July mask"

                def formula(person, period, parameters):
                    return np.full(person.count, period.start.month == 7, dtype=bool)

            class az_jan_int_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Jan interest_income wrapper"
                defined_for = "is_jan_p"
                adds = ["interest_income"]

            class az_jul_taxint_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Jul taxable_interest_income wrapper"
                defined_for = "is_jul_p"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = [
                    "taxable_private_pension_income",
                    "az_jan_int_wrap",
                    "az_jul_taxint_wrap",
                ]

            for v in (is_jan_p, is_jul_p, az_jan_int_wrap, az_jul_taxint_wrap):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_az_dual = _batch4_sim(
        reform=AzDualInterestPathsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_784},
                    "taxable_interest_income": {YEAR: 1_200},
                    "tax_exempt_interest_income": {YEAR: 1_200},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_dual.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.01)
    assert bool(sim_az_dual.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_dual

    # 4 (Round-22 P2 #4): AZ TaxUnit wrapper summing a head-only Person wrapper
    # must evaluate person-level defined_for BEFORE TaxUnit.sum() (non-head $2,980 passes).
    class AzTaxUnitHeadOnlyWrapReform(Reform):
        def apply(self):
            class az_head_int_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "Head-only interest wrapper"
                defined_for = "is_tax_unit_head"
                adds = ["taxable_interest_income"]

            class az_tu_int_wrap(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "TaxUnit interest wrapper"
                adds = ["az_head_int_wrap"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_tu_int_wrap"]

            for v in (az_head_int_wrap, az_tu_int_wrap):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_az_tu = _batch4_sim(
        reform=AzTaxUnitHeadOnlyWrapReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 0},
                    "taxable_interest_income": {YEAR: 1_200},
                },
                "spouse": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 0},
                },
            },
            "marital_units": {"m": {"members": ["head", "spouse"]}},
            "tax_units": {"tu": {"members": ["head", "spouse"]}},
            "households": {
                "h": {"members": ["head", "spouse"], "state_code": {YEAR: "AZ"}}
            },
        },
    )
    assert float(
        sim_az_tu.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_az_tu.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])


def test_batch4_round23_regressions():
    """Guard all 3 Batch 4 Round-23 findings (2-person Dec axis sweeps, warm-branch same-value write, AZ Household->TaxUnit wrapper non-double-count)."""
    from policyengine_core.periods import YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Household, Person, TaxUnit

    def _two_nm_people(p2_has_dec=True):
        p1 = {
            "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
            "medicaid_ltss_setting": {
                "2026-12": "INSTITUTIONAL",
                "2027-03": "INSTITUTIONAL",
            },
            "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-03": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-12": 1,
                "2027-03": 1,
            },
            "medicaid_ltss_has_community_spouse": {"2026-12": True, "2027-03": True},
            "medicaid_ltss_is_initial_eligibility_determination": {"2027-03": False},
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-12": 400_000,
                "2027-03": 400_000,
            },
        }
        p2 = {
            **p1,
            "medicaid_ltss_is_initial_eligibility_determination": (
                {"2026-12": False, "2027-03": False}
                if p2_has_dec
                else {"2027-03": False}
            ),
        }
        return {
            "people": {"p1": p1, "p2": p2},
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h": {
                    "members": ["p1", "p2"],
                    "state_code": {"2026": "NM", "2027": "NM"},
                }
            },
        }

    # 1a (Round-23 P1). Two-person Dec axis sweep where only p2 has a Dec input:
    # p1 swept [0, 1] -> [$168,720, $168,720, $162,660, $168,720].
    sit_axis_p2 = _two_nm_people(p2_has_dec=True)
    sit_axis_p2["axes"] = [
        [
            {
                "name": "medicaid_ltss_is_initial_eligibility_determination",
                "min": 0,
                "max": 1,
                "count": 2,
                "period": "2026-12",
                "index": 0,
            }
        ]
    ]
    np.testing.assert_allclose(
        _batch4_sim(situation=sit_axis_p2).calculate("medicaid_ltss_csra", "2027-03"),
        [168_720, 168_720, 162_660, 168_720],
        atol=0.01,
    )

    # 1b (Round-23 P1). Two-person Dec axis sweep where NEITHER person has a Dec input:
    # unswept p2's padded True must NOT become a 2026 determination.
    sit_axis_neither = _two_nm_people(p2_has_dec=False)
    sit_axis_neither["axes"] = sit_axis_p2["axes"]
    np.testing.assert_allclose(
        _batch4_sim(situation=sit_axis_neither).calculate(
            "medicaid_ltss_csra", "2027-03"
        ),
        [168_720, 168_720, 162_660, 168_720],
        atol=0.01,
    )

    # 1c (Round-23 P1). Warm branch writing [True, False] (same inherited values as parent)
    # must immediately invalidate cached $168,720 -> [$162,660, $168,720] and stay consistent
    # after drop_computed_arrays().
    sim_warm = _batch4_sim(situation=_two_nm_people(p2_has_dec=True))
    np.testing.assert_allclose(
        sim_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [168_720, 168_720],
        atol=0.01,
    )
    b_warm = sim_warm.get_branch("explicit_same_vals")
    np.testing.assert_allclose(
        b_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [168_720, 168_720],
        atol=0.01,
    )
    b_warm.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True, False]
    )
    np.testing.assert_allclose(
        b_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [162_660, 168_720],
        atol=0.01,
    )
    b_warm.drop_computed_arrays()
    np.testing.assert_allclose(
        b_warm.calculate("medicaid_ltss_csra", "2027-03"),
        [162_660, 168_720],
        atol=0.01,
    )

    # 2 (Round-23 P2 #1). AZ Household wrapper over TaxUnit wrapper carrying $1,200
    # annual interest in a 2-person household must NOT double-count ($3,000 stays ineligible).
    class AzHouseholdOverTaxUnitReform(Reform):
        def apply(self):
            class az_tu_wrap_r23(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "TaxUnit interest wrapper"
                adds = ["taxable_interest_income"]

            class az_hh_wrap_r23(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Household interest wrapper"
                adds = ["az_tu_wrap_r23"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_hh_wrap_r23"]

            for v in (az_tu_wrap_r23, az_hh_wrap_r23):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_az_hh = _batch4_sim(
        reform=AzHouseholdOverTaxUnitReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 0},
                    "taxable_interest_income": {YEAR: 1_200},
                },
                "spouse": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                    "taxable_interest_income": {YEAR: 0},
                },
            },
            "marital_units": {"m": {"members": ["head", "spouse"]}},
            "tax_units": {"tu": {"members": ["head", "spouse"]}},
            "households": {
                "h": {"members": ["head", "spouse"], "state_code": {YEAR: "AZ"}}
            },
        },
    )
    assert float(
        sim_az_hh.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(3_000.0, abs=0.01)
    assert not bool(sim_az_hh.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])


def test_batch4_round24_regressions():
    """Guard all 4 Batch 4 Round-24 findings:
    1. P1: parent post-fork set_input on medicaid_ltss_is_initial_eligibility_determination
       must not mutate an existing child branch's write history after drop_computed_arrays().
    2. P2 #1: NM tuple axes preserve determination markers for swept and unswept people.
    3. P2 #2: AZ TaxUnit -> Person -> Household wrapper chain resets cur_ent at Person
       so household aggregation excludes full $200/mo ($2,980 -> True).
    4. P2 #3: TN Case 44 + 1c ($132,000.02 + $2,000.02 > $134,000.03) and TN/TX
       $132,000.19 vs $132,000.18 limit both fail closed."""
    from policyengine_core.reforms import Reform
    from policyengine_us.entities import Household, Person, TaxUnit
    from policyengine_us.model_api import YEAR as PE_YEAR
    from policyengine_us.model_api import Variable

    # 1. Parent post-fork set_input must not leak into existing child branch.
    sim_nm = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {2026: 75, 2027: 76},
                    "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-01": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-12": 2_000,
                        "2027-01": 2_000,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2026-12": 168_720,
                        "2027-01": 168_720,
                    },
                },
                "b": {
                    "age": {2026: 75, 2027: 76},
                    "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-12": False,
                        "2027-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-12": 2_000,
                        "2027-01": 2_000,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2026-12": 162_660,
                        "2027-01": 162_660,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {2026: "NM", 2027: "NM"}},
                "h2": {"members": ["b"], "state_code": {2026: "NM", 2027: "NM"}},
            },
        }
    )
    sim_nm.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-03", [False, False]
    )
    child_nm = sim_nm.get_branch("child_nm_iso")
    assert float(
        child_nm.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(168_720, abs=0.01)
    assert bool(
        child_nm.calculate("medicaid_ltss_csra_resource_eligible", "2027-01")[0]
    )
    sim_nm.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True, False]
    )
    child_nm.drop_computed_arrays()
    assert float(
        child_nm.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(168_720, abs=0.01)
    assert bool(
        child_nm.calculate("medicaid_ltss_csra_resource_eligible", "2027-01")[0]
    )

    # 2. NM tuple axes preserve determination markers.
    for b_has_dec in (True, False):
        b_init = (
            {"2026-12": False, "2027-01": False} if b_has_dec else {"2027-01": False}
        )
        sim_tup = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {2026: 75, 2027: 76},
                        "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                        "medicaid_ltss_setting": {
                            "2026-12": "INSTITUTIONAL",
                            "2027-01": "INSTITUTIONAL",
                        },
                        "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1,
                            "2027-01": 1,
                        },
                        "medicaid_ltss_has_community_spouse": {
                            "2026-12": True,
                            "2027-01": True,
                        },
                        "medicaid_ltss_is_initial_eligibility_determination": {
                            "2027-01": False
                        },
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-12": 400_000,
                            "2027-01": 400_000,
                        },
                    },
                    "b": {
                        "age": {2026: 75, 2027: 76},
                        "is_ssi_aged_blind_disabled": {2026: True, 2027: True},
                        "medicaid_ltss_setting": {
                            "2026-12": "INSTITUTIONAL",
                            "2027-01": "INSTITUTIONAL",
                        },
                        "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2026-12": 1,
                            "2027-01": 1,
                        },
                        "medicaid_ltss_has_community_spouse": {
                            "2026-12": True,
                            "2027-01": True,
                        },
                        "medicaid_ltss_is_initial_eligibility_determination": b_init,
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-12": 400_000,
                            "2027-01": 400_000,
                        },
                    },
                },
                "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
                "households": {
                    "h1": {"members": ["a"], "state_code": {2026: "NM", 2027: "NM"}},
                    "h2": {"members": ["b"], "state_code": {2026: "NM", 2027: "NM"}},
                },
                "axes": (
                    (
                        {
                            "name": "medicaid_ltss_is_initial_eligibility_determination",
                            "min": 0,
                            "max": 1,
                            "count": 2,
                            "period": "2026-12",
                            "index": 0,
                        },
                    ),
                ),
            }
        )
        csra_2027 = sim_tup.calculate("medicaid_ltss_csra", "2027-01")
        # Axis point 1 has a=True in Dec 2026 -> $162,660 persists in Jan 2027;
        # b never had Dec True -> $168,720 in Jan 2027.
        assert float(csra_2027[2]) == pytest.approx(162_660, abs=0.01)
        assert float(csra_2027[3]) == pytest.approx(168_720, abs=0.01)

    # 3. AZ TaxUnit -> Person -> Household chain excludes full $200/mo -> $2,980 passes.
    class AzTuPersonHhReform(Reform):
        def apply(self):
            class az_tu_r24(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "AZ TU interest R24"
                adds = ["taxable_interest_income"]

            class az_person_r24(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "AZ person wrapper over TU R24"
                adds = ["az_tu_r24"]

            class az_hh_r24(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "AZ HH wrapper over person R24"
                adds = ["az_person_r24"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_hh_r24"]

            for v in (az_tu_r24, az_person_r24, az_hh_r24):
                if self.get_variable(v.__name__) is None:
                    self.add_variable(v)
                else:
                    self.update_variable(v)
            self.update_variable(ssi_unearned_income)

    sim_tph = _batch4_sim(
        reform=AzTuPersonHhReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 0},
                    "taxable_interest_income": {YEAR: 1_200},
                },
                "spouse": {
                    "age": {YEAR: 74},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 0},
                },
            },
            "marital_units": {"m": {"members": ["head", "spouse"]}},
            "tax_units": {"tu": {"members": ["head", "spouse"]}},
            "households": {
                "h": {"members": ["head", "spouse"], "state_code": {YEAR: "AZ"}}
            },
        },
    )
    assert float(
        sim_tph.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_tph.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # 4. Above-limit float32 boundaries fail closed in TN and TX.
    sim_res = _batch4_sim(
        situation={
            "people": {
                "tn_case44_plus_1c_fails": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 264_000.06
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 132_000.02},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 2_000.02
                    },
                },
                "tn_132000_19_fails": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 260_000.36
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 132_000.19},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                },
                "tx_132000_19_fails": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 260_000.36
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 132_000.19},
                    "medicaid_ltss_community_spouse_countable_resources": {PERIOD: 0},
                },
            },
            "marital_units": {
                "m1": {"members": ["tn_case44_plus_1c_fails"]},
                "m2": {"members": ["tn_132000_19_fails"]},
                "m3": {"members": ["tx_132000_19_fails"]},
            },
            "households": {
                "h_tn": {
                    "members": ["tn_case44_plus_1c_fails", "tn_132000_19_fails"],
                    "state_code": {YEAR: "TN"},
                },
                "h_tx": {
                    "members": ["tx_132000_19_fails"],
                    "state_code": {YEAR: "TX"},
                },
            },
        }
    )
    assert list(sim_res.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)) == [
        False,
        False,
        False,
    ]


def test_batch4_round25_regressions():
    """Guard non-YAML Batch 4 Round-25 findings: NumPy axis index, dump/restore branch determinations, AZ defined_for + TaxUnit precision, and set_input exact-cent residuals."""
    import tempfile
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_us.entities import Person, TaxUnit
    from policyengine_us.model_api import YEAR as PE_YEAR, Variable

    # 1. NumPy integer axis index (np.int64(0)) preserves NM determination markers.
    for second_has_dec in (True, False):
        p2 = {
            "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
            "medicaid_ltss_setting": {
                "2026-12": "INSTITUTIONAL",
                "2027-01": "INSTITUTIONAL",
            },
            "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-12": 1,
                "2027-01": 1,
            },
            "medicaid_ltss_has_community_spouse": {
                "2026-12": True,
                "2027-01": True,
            },
            "medicaid_ltss_is_initial_eligibility_determination": (
                {"2026-12": True, "2027-01": False}
                if second_has_dec
                else {"2027-01": False}
            ),
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-12": 400_000,
                "2027-01": 400_000,
            },
        }
        sit_np_ax = {
            "people": {
                "swept_nm": {
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-12": False,
                        "2027-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                },
                "other_nm": p2,
            },
            "marital_units": {
                "m1": {"members": ["swept_nm"]},
                "m2": {"members": ["other_nm"]},
            },
            "households": {
                "h1": {
                    "members": ["swept_nm"],
                    "state_code": {"2026": "NM", "2027": "NM"},
                },
                "h2": {
                    "members": ["other_nm"],
                    "state_code": {"2026": "NM", "2027": "NM"},
                },
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_initial_eligibility_determination",
                        "period": "2026-12",
                        "index": np.int64(0),
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
        sb_np = SimulationBuilder().build_from_entities(system, sit_np_ax)
        csra_2027 = sb_np.calculate("medicaid_ltss_csra", "2027-01")
        # Axes expands [swept(False), other, swept(True), other] -> index 2 is swept(True) = $162,660.
        assert float(csra_2027[2]) == pytest.approx(162_660, abs=0.01)
        expected_other = 162_660 if second_has_dec else 168_720
        assert float(csra_2027[1]) == pytest.approx(expected_other, abs=0.01)
        assert float(csra_2027[3]) == pytest.approx(expected_other, abs=0.01)

    # 2. Core dump_simulation / restore_simulation preserves explicit branch determinations.
    base_branch_sim = _batch4_sim(
        situation={
            "people": {
                "nm_p": {
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-12": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-12": "NONE", "2027-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-12": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-12": True,
                        "2027-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2027-01": False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-12": 400_000,
                        "2027-01": 400_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["nm_p"]}},
            "households": {
                "h": {"members": ["nm_p"], "state_fips": {"2026": 35, "2027": 35}}
            },
        }
    )
    assert float(
        base_branch_sim.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(168_720, abs=0.01)
    branch_sim = base_branch_sim.get_branch("explicit_dec")
    branch_sim.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2026-12", [True]
    )
    assert float(
        branch_sim.calculate("medicaid_ltss_csra", "2027-01")[0]
    ) == pytest.approx(162_660, abs=0.01)
    with tempfile.TemporaryDirectory() as dump_dir:
        branch_sim.drop_computed_arrays()
        dump_simulation(branch_sim, dump_dir)
        restored = restore_simulation(dump_dir, branch_sim.tax_benefit_system)
        assert float(
            restored.calculate("medicaid_ltss_csra", "2027-01")[0]
        ) == pytest.approx(162_660, abs=0.01)

    # 3. AZ top-level ssi_unearned_income reform with defined_for + adds still excludes interest ($2,980 passes).
    class AzDefinedForSsiReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                defined_for = "is_tax_unit_head"
                adds = ["taxable_private_pension_income", "taxable_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_az_df = _batch4_sim(
        reform=AzDefinedForSsiReform,
        situation={
            "people": {
                "head": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 240},
                }
            },
            "marital_units": {"m": {"members": ["head"]}},
            "tax_units": {"tu": {"members": ["head"]}},
            "households": {"h": {"members": ["head"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_df.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_az_df.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4. AZ TaxUnit wrapper over $66,000.02 + $66,000 interest uses identical float64 precision -> $2,982.00 passes.
    class AzTuPrecisionReform(Reform):
        def apply(self):
            class az_tu_int_prec(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "AZ TU interest precision"
                adds = ["taxable_interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["taxable_private_pension_income", "az_tu_int_prec"]

            if self.get_variable("az_tu_int_prec") is None:
                self.add_variable(az_tu_int_prec)
            else:
                self.update_variable(az_tu_int_prec)
            self.update_variable(ssi_unearned_income)

    sim_az_prec = _batch4_sim(
        reform=AzTuPrecisionReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_784},
                    "taxable_interest_income": {YEAR: 66_000.02},
                },
                "b": {
                    "age": {YEAR: 70},
                    "taxable_interest_income": {YEAR: 66_000.00},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_prec.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_982.0, abs=0.0005)
    assert bool(sim_az_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 5. Direct set_input preserves exact-cent residuals for $752,000.01 home equity and $2,000.99 + $162,659.01.
    sim_set = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 400_000
                    },
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    sim_set.set_input("medicaid_ltss_home_market_value", PERIOD, [752_000.01])
    assert not bool(sim_set.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    sim_set.set_input(
        "medicaid_ltss_individual_countable_resources", PERIOD, [2_000.99]
    )
    sim_set.set_input(
        "medicaid_ltss_non_delaware_community_spouse_countable_resources",
        PERIOD,
        [162_659.01],
    )
    assert bool(sim_set.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])


def test_batch4_round26_regressions(tmp_path):
    """Batch 4 Round-26/27 non-YAML regressions: axis/flat/expression precision, direct Core branch dump/restore provenance, and AZ monthly reform with out-of-mask explicit override."""
    from policyengine_core.periods import MONTH as PE_MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.system import system

    # 1. Home-equity precision on AZ axis [752_000, 752_000.01], flat Core build_from_variables, and numeric string expression "752000 + 0.01" (nested and flat).
    sim_ax = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_home_market_value",
                        "min": 752_000,
                        "max": 752_000.01,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(sim_ax.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
    ]
    del sim_ax

    for mv in (752_000.01, "752000 + 0.01"):
        sim_flat = SimulationBuilder().build_from_variables(
            system,
            {
                "state_code": {YEAR: "AZ"},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                "medicaid_ltss_home_market_value": {PERIOD: mv},
            },
        )
        assert not bool(
            sim_flat.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
        )

    sim_expr_nested = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1},
                    "medicaid_ltss_home_market_value": {PERIOD: "752000 + 0.01"},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        }
    )
    assert not bool(
        sim_expr_nested.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )
    del sim_expr_nested

    # 2. Direct Core SimulationBuilder branch preserves determination provenance across dump + restore + cache clear.
    nm_branch_sit = {
        "people": {
            "p0": {
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-01": False
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2025-12": 400_000
                },
            },
            "p1": {
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2025-12": False,
                    "2026-01": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-01": 400_000
                },
            },
        },
        "marital_units": {
            "m0": {"members": ["p0"]},
            "m1": {"members": ["p1"]},
        },
        "households": {
            "h0": {"members": ["p0"], "state_code": {"2025": "NM", "2026": "NM"}},
            "h1": {"members": ["p1"], "state_code": {"2025": "NM", "2026": "NM"}},
        },
    }
    core_sim = SimulationBuilder().build_from_entities(system, nm_branch_sit)
    core_branch = core_sim.get_branch("b")
    core_branch.set_input(
        "medicaid_ltss_is_initial_eligibility_determination", "2025-12", [True, False]
    )
    assert float(
        core_branch.calculate("medicaid_ltss_csra", "2026-01")[0]
    ) == pytest.approx(157_920, abs=0.01)
    dump_dir = tmp_path / "core_branch_dump"
    core_branch.drop_computed_arrays()
    dump_simulation(core_branch, str(dump_dir))
    del core_branch
    restored = restore_simulation(str(dump_dir), system)
    restored.delete_arrays("medicaid_ltss_csra")
    assert float(
        restored.calculate("medicaid_ltss_csra", "2026-01")[0]
    ) == pytest.approx(157_920, abs=0.01)

    # 3. AZ January-only monthly wrapper ($120 in Jan OR explicit $120 override directly on wrapper in Feb) + $35,760 annual pension = $2,990/mo -> False.
    class AzJanMonthlyPaymentReform(Reform):
        def apply(self):
            class is_jan_pay(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "January payment flag"

                def formula(person, period, parameters):
                    return np.full(
                        len(person("age", period)), period.start.month == 1, dtype=bool
                    )

            class az_monthly_unearned_pmt(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Monthly unearned payment"
                default_value = 0.0

            class az_jan_monthly_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "January-only monthly wrapper"
                defined_for = "is_jan_pay"
                adds = ["az_monthly_unearned_pmt"]

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "az_jan_monthly_wrap"]

            for v_cls in (is_jan_pay, az_monthly_unearned_pmt, az_jan_monthly_wrap):
                if v_cls.__name__ in self.variables:
                    self.update_variable(v_cls)
                else:
                    if self.get_variable(v_cls.__name__) is None:
                        self.add_variable(v_cls)
                    else:
                        self.update_variable(v_cls)
            self.update_variable(ssi_unearned_income)

    for extra_inputs in (
        {"az_monthly_unearned_pmt": {"2026-01": 120, "2026-02": 0}},
        {"az_jan_monthly_wrap": {"2026-02": 120}},
    ):
        sim_az_m = _batch4_sim(
            reform=AzJanMonthlyPaymentReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 72},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: 35_760},
                        **extra_inputs,
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            },
        )
        assert float(
            sim_az_m.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(2_990.0, abs=0.01)
        assert not bool(
            sim_az_m.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )

    # 4 (R28 P2 #1): All-year-inactive defined_for wrapper still honors explicit $120 Feb override + $35,760 annual pension = $2,990/mo -> False.
    class AzInactiveMonthlyWrapperReform(Reform):
        def apply(self):
            class is_never_pay(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Always-false monthly flag"

                def formula(person, period, parameters):
                    return np.zeros(len(person("age", period)), dtype=bool)

            class az_inactive_monthly_pmt(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Inactive monthly payment"
                default_value = 0.0

            class az_inactive_monthly_wrap(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "All-year-inactive monthly wrapper"
                defined_for = "is_never_pay"
                adds = ["az_inactive_monthly_pmt"]

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "az_inactive_monthly_wrap"]

            for v_cls in (
                is_never_pay,
                az_inactive_monthly_pmt,
                az_inactive_monthly_wrap,
            ):
                if v_cls.__name__ in self.variables:
                    self.update_variable(v_cls)
                else:
                    if self.get_variable(v_cls.__name__) is None:
                        self.add_variable(v_cls)
                    else:
                        self.update_variable(v_cls)
            self.update_variable(ssi_unearned_income)

    sim_az_inactive = _batch4_sim(
        reform=AzInactiveMonthlyWrapperReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "az_inactive_monthly_wrap": {"2026-02": 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_inactive.calculate("medicaid_ltss_individual_countable_income", PERIOD)[
            0
        ]
    ) == pytest.approx(2_990.0, abs=0.01)
    assert not bool(
        sim_az_inactive.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_inactive

    # 5 (R29 P2 #1): All-year-inactive defined_for on excluded interest leaf still excludes direct $120 Feb interest override ($35,760 pension -> $2,980/mo -> True).
    class AzInactiveInterestReform(Reform):
        def apply(self):
            class is_never_int(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "Always-false interest flag"

                def formula(person, period, parameters):
                    return np.zeros(len(person("age", period)), dtype=bool)

            class taxable_interest_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "Monthly inactive taxable interest"
                defined_for = "is_never_int"
                default_value = 0.0

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "taxable_interest_income"]

            if "is_never_int" in self.variables:
                self.update_variable(is_never_int)
            else:
                if self.get_variable(is_never_int.__name__) is None:
                    self.add_variable(is_never_int)
                else:
                    self.update_variable(is_never_int)
            self.update_variable(taxable_interest_income)
            self.update_variable(ssi_unearned_income)

    sim_az_int = _batch4_sim(
        reform=AzInactiveInterestReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {"2026-02": 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_980.0, abs=0.01)
    assert bool(sim_az_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_int

    # 6 (R30 P2 #1): Direct monthly override on reformed monthly ssi_unearned_income ($35,760 pension + $3,100 Feb override -> $2,990/mo -> fails $2,982 cap).
    class AzMonthlySsiUnearnedReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH
                adds = ["taxable_private_pension_income"]

            self.update_variable(ssi_unearned_income)

    sim_az_mo_ov = _batch4_sim(
        reform=AzMonthlySsiUnearnedReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "ssi_unearned_income": {"2026-02": 3_100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_mo_ov.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_990.0, abs=0.01)
    assert not bool(
        sim_az_mo_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_az_mo_ov

    # 7 (R30 P2 #2): Annual stock snapshot & declined CSRMA (2026) preserve 1-cent
    # precision without dividing residuals by 12:
    # 320_000.01 / 2 = 160_000.005; minus 150_000.01 declined = 9_999.995 cap;
    # 11_999.99 - 9_999.995 = 1_999.995 <= 2_000 (pass); 12_000.00 -> 2_000.005 (fail).
    sim_tn_ann = _batch4_sim(
        situation={
            "people": {
                "tn_pass": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        YEAR: 320_000.01
                    },
                    "tn_medicaid_ltss_declined_csrma": {YEAR: 150_000.01},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {YEAR: 15_000.00},
                    "medicaid_ltss_countable_resources": {PERIOD: 11_999.99},
                },
                "tn_fail": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        YEAR: 320_000.01
                    },
                    "tn_medicaid_ltss_declined_csrma": {YEAR: 150_000.01},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {YEAR: 15_000.00},
                    "medicaid_ltss_countable_resources": {PERIOD: 12_000.00},
                },
            },
            "marital_units": {
                "m1": {"members": ["tn_pass"]},
                "m2": {"members": ["tn_fail"]},
            },
            "households": {
                "h1": {"members": ["tn_pass"], "state_code": {YEAR: "TN"}},
                "h2": {"members": ["tn_fail"], "state_code": {YEAR: "TN"}},
            },
        }
    )
    assert list(
        sim_tn_ann.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [
        True,
        False,
    ]
    del sim_tn_ann

    # 8 (R31 P2 #1): Monthly override on reformed monthly ssi_unearned_income only
    # suppresses AZ interest exclusion in the overridden month, keeping the 11
    # formula-derived months excluded ($110/12 -> $2,981.67 <= $2,982 -> eligible).
    class AzMonthlySsiWithInterestReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH
                adds = ["taxable_private_pension_income", "taxable_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_az_mo_int = _batch4_sim(
        reform=AzMonthlySsiWithInterestReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 120},
                    "ssi_unearned_income": {"2026-02": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_mo_int.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_981.67, abs=0.01)
    assert bool(sim_az_mo_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_mo_int

    # 9 (R31 P2 #2): Annual nm_medicaid_ltss_prior_csra_award is STOCK (not divided by 12).
    sim_nm_stock = _batch4_sim(
        situation={
            "people": {
                "nm_pass": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {YEAR: 150_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                }
            },
            "marital_units": {"m": {"members": ["nm_pass"]}},
            "households": {"h": {"members": ["nm_pass"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert bool(
        sim_nm_stock.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_nm_stock

    # 10 (R31 P2 #3): Direct input on home_market_value retains 1-cent precision
    # residual even when a Reform attaches a formula to home_market_value.
    class HomeValueFormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_home_market_value(Variable):
                def formula(person, period, parameters):
                    return 0

            self.update_variable(medicaid_ltss_home_market_value)

    sim_hv_ref = _batch4_sim(
        reform=HomeValueFormulaReform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {PERIOD: 752_000.01},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert not bool(
        sim_hv_ref.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )
    del sim_hv_ref

    # 11 (R32 P2 #1): Monthly ssi_unearned_income with March 1 formula excludes only Jan $10 interest -> $2,998.33 -> ineligible.
    class AzMarchFormulaReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH

                def formula_2026_03_01(person, period, parameters):
                    return person("taxable_private_pension_income", period) + 20.0

            self.update_variable(ssi_unearned_income)

    sim_az_mar = _batch4_sim(
        reform=AzMarchFormulaReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 35_760},
                    "taxable_interest_income": {YEAR: 120},
                    "ssi_unearned_income": {"2026-02": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_mar.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_998.33, abs=0.02)
    assert not bool(sim_az_mar.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_mar

    # 12 (R32 P2 #2): Monthly ssi_unearned_income adds monthly parameter ($994/mo * 11) -> $3,452.83 -> ineligible.
    class AzMonthlyParamAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                definition_period = PE_MONTH
                adds = [
                    "taxable_private_pension_income",
                    "taxable_interest_income",
                    "gov.ssa.ssi.amount.individual",
                ]

            self.update_variable(ssi_unearned_income)

    sim_az_par = _batch4_sim(
        reform=AzMonthlyParamAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 72},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                    "taxable_interest_income": {YEAR: 120},
                    "ssi_unearned_income": {"2026-02": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert float(
        sim_az_par.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_452.83, abs=0.02)
    assert not bool(sim_az_par.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_az_par

    # 13 (R32 P2 #3): Direct annual NM prior CSRA award & awaiting transfer preserve 1-cent residuals under formula reforms.
    class NmAwardFormulaReform(Reform):
        def apply(self):
            class nm_medicaid_ltss_prior_csra_award(Variable):
                def formula(person, period, parameters):
                    return 0.0

            self.update_variable(nm_medicaid_ltss_prior_csra_award)

    sim_nm_ref = _batch4_sim(
        reform=NmAwardFormulaReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {YEAR: 150_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_nm_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim_nm_ref

    # 14 (R32 P2 #4): Reformed medicaid_ltss_csra returning $150,000.01 is NOT replaced by baseline $150,000.02.
    class CsraMinusCentReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 150_000.01)

            self.update_variable(medicaid_ltss_csra)

    sim_csra_ref = _batch4_sim(
        reform=CsraMinusCentReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {YEAR: 150_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_csra_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_csra_ref

    # 15 (R32 P2 #5): January home-value axis must NOT contaminate February exact $752,000 direct input.
    sim_hv_ax = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-02": 752_000},
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_home_market_value",
                        "period": "2026-01",
                        "min": 752_000.01,
                        "max": 752_000.02,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_hv_ax.calculate("medicaid_ltss_home_equity_eligible", "2026-02")
    ) == [
        True,
        True,
    ]
    del sim_hv_ax

    # 16 (R32 P2 #6): Home-value `adds` reform in Feb must NOT reuse Jan's carried 1-cent residual.
    class HvAddsReform(Reform):
        def apply(self):
            class medicaid_ltss_home_market_value(Variable):
                adds = ["medicaid_ltss_home_encumbrances"]

            self.update_variable(medicaid_ltss_home_market_value)

    sim_hv_adds = _batch4_sim(
        reform=HvAddsReform,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-01": 752_000.01},
                    "medicaid_ltss_home_encumbrances": {
                        "2026-01": 0,
                        "2026-02": 752_000,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert bool(
        sim_hv_adds.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0]
    )


def test_batch4_round33_regressions():
    """Verify all 9 Batch 4 Round-33 P2 fixes."""
    import numpy as np
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH, USD

    # 1 (P2 #1): AZ nested monthly variable with March 1 formula -> $2,996.67 & ineligible.
    class nested_m_march_formula(Variable):
        value_type = float
        entity = Person
        label = "Nested monthly March formula"
        unit = USD
        definition_period = MONTH
        adds = ["pension_income", "interest_income"]

    class r1(Reform):
        def apply(self):
            if "nested_m_march_formula" not in self.variables:
                self.add_variable(nested_m_march_formula)

            class nested_m_march_formula_upd(Variable):
                def formula_2026_03_01(person, period, parameters):
                    return person("pension_income", period) + 20.0

            nested_m_march_formula_upd.__name__ = "nested_m_march_formula"
            self.update_variable(nested_m_march_formula_upd)
            self.update_variable(
                type(
                    "ssi_unearned_income",
                    (Variable,),
                    {
                        "adds": ["nested_m_march_formula"],
                        "formula": None,
                    },
                )
            )

    sim1 = _batch4_sim(
        reform=r1,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "pension_income": {2026: 35_760},
                    "taxable_interest_income": {2026: 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    ci1 = float(
        sim1.calculate("medicaid_ltss_individual_countable_income", "2026-07")[0]
    )
    assert abs(ci1 - 2_996.67) < 0.02, f"Expected ~2996.67, got {ci1}"
    assert not bool(sim1.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim1

    # 2 (P2 #2): AZ nested monthly variable summing monthly parameter -> $3,494 & ineligible.
    class nested_m_param(Variable):
        value_type = float
        entity = Person
        label = "Nested monthly param sum"
        unit = USD
        definition_period = MONTH
        adds = ["pension_income", "interest_income", "gov.ssa.ssi.amount.individual"]

    class r2(Reform):
        def apply(self):
            if "nested_m_param" not in self.variables:
                self.add_variable(nested_m_param)
            self.update_variable(
                type(
                    "ssi_unearned_income",
                    (Variable,),
                    {"adds": ["nested_m_param"], "formula": None},
                )
            )

    sim2 = _batch4_sim(
        reform=r2,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "pension_income": {2026: 30_000},
                    "taxable_interest_income": {2026: 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    ci2 = float(
        sim2.calculate("medicaid_ltss_individual_countable_income", "2026-07")[0]
    )
    assert abs(ci2 - 3_494.0) < 0.05, f"Expected ~3494, got {ci2}"
    assert not bool(sim2.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim2

    # 3 (P2 #3): AZ monthly ssi_unearned_income.adds dated parameter changing in March -> $3,328.33 & ineligible.
    class r3(Reform):
        def apply(self):
            p_node = Parameter(
                "custom_az_adds",
                data={
                    "values": {
                        "2026-01-01": ["pension_income", "interest_income"],
                        "2026-03-01": [
                            "pension_income",
                            "gov.ssa.ssi.amount.individual",
                        ],
                    }
                },
            )
            if "custom_az_adds" not in self.parameters.gov.children:
                self.parameters.gov.add_child("custom_az_adds", p_node)
            self.update_variable(
                type(
                    "ssi_unearned_income",
                    (Variable,),
                    {
                        "definition_period": MONTH,
                        "adds": "gov.custom_az_adds",
                        "formula": None,
                    },
                )
            )

    sim3 = _batch4_sim(
        reform=r3,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "pension_income": {2026: 30_000},
                    "taxable_interest_income": {2026: 120},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    ci3 = float(
        sim3.calculate("medicaid_ltss_individual_countable_income", "2026-07")[0]
    )
    assert abs(ci3 - 3_328.33) < 0.05, f"Expected ~3328.33, got {ci3}"
    assert not bool(sim3.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim3

    # 4 (P2 #4): NM reformed CSRA $150,000.02 retains exact cent precision -> True.
    class r4(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return 150_000.02

            self.update_variable(medicaid_ltss_csra)

    sim4 = _batch4_sim(
        reform=r4,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": False
                    },
                    "medicaid_ltss_countable_resources": {"2026-07": 152_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-07": 150_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "NM"}}},
        },
    )
    assert bool(sim4.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0])
    del sim4

    # 5 (P2 #5): NM exact transfer $150,000.125 preserves $152,000.13 resource residual -> $2,000.005 -> False.
    sim5 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-07": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2026-07": 155_000},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-07": 150_000.125
                    },
                    "medicaid_ltss_countable_resources": {"2026-07": 152_000.13},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "NM"}}},
        }
    )
    assert not bool(
        sim5.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0]
    )
    del sim5

    # 6 (P2 #6): TN adds reform on tn_medicaid_ltss_declined_csrma does not reuse January's residual.
    class r6(Reform):
        def apply(self):
            class tn_medicaid_ltss_declined_csrma(Variable):
                adds = [
                    "gov.hhs.medicaid.eligibility.long_term_care.financial.federal.csra.minimum"
                ]

            self.update_variable(tn_medicaid_ltss_declined_csrma)

    sim6 = _batch4_sim(
        reform=r6,
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False,
                        "2026-02": False,
                    },
                    "tn_medicaid_ltss_declined_csrma": {"2026-01": 32_532.002},
                    "medicaid_ltss_csra": {"2026-02": 100_000},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-02": 67_468
                    },
                    "medicaid_ltss_countable_resources": {"2026-02": 69_468},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "TN"}}},
        },
    )
    assert bool(sim6.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0])
    del sim6

    # 7 (P2 #7): NM 2024 historical CSRA preserves $31,290 state minimum (8.200.510.11 NMAC).
    sim7 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {2024: 73, 2026: 75},
                    "is_ssi_aged_blind_disabled": {2024: True, 2026: True},
                    "medicaid_ltss_setting": {
                        "2024-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2024-12": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2024-12": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2024-12": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2024-12": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2024-12": 40_000,
                        "2026-01": 40_000,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {2024: "NM", 2026: "NM"}}
            },
        }
    )
    assert float(sim7.calculate("medicaid_ltss_csra", "2026-01")[0]) == 31_290.0
    del sim7

    # 8 (P2 #8): Empty adds=[] reform on home market value preserves January carried cent in February.
    class r8(Reform):
        def apply(self):
            class medicaid_ltss_home_market_value(Variable):
                adds = []

            self.update_variable(medicaid_ltss_home_market_value)

    sim8 = _batch4_sim(
        reform=r8,
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_market_value": {"2026-01": 752_000.01},
                    "medicaid_ltss_home_ownership_share": {"2026-01": 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "AZ"}}},
        },
    )
    assert not bool(sim8.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    del sim8

    # 9 (P2 #9): Changing NM initial-determination flag via set_input invalidates home-equity & composite eligibility.
    sim9 = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-01": 1_000},
                    "medicaid_ltss_countable_resources": {"2026-01": 2_000},
                    "medicaid_ltss_home_market_value": {"2026-01": 800_000},
                    "medicaid_ltss_home_ownership_share": {"2026-01": 1.0},
                    "nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity": {
                        "2026-01": True
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2026: "NM"}}},
        }
    )
    assert not bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-01")[0])
    assert not bool(
        sim9.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-01")[0]
    )
    sim9.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-01",
        np.array([False]),
    )
    assert bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-01")[0])
    assert bool(
        sim9.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-01")[0]
    )


def test_batch4_round34_regressions():
    """Verify all 9 Batch 4 Round-34 P2 fixes."""
    import numpy as np
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, TaxUnit, MONTH, USD

    # 1 (P2 #1): AZ dated adds parameter null in Jan-Feb, $994 Mar-Dec -> $3,328.33 without TypeError.
    class AzDatedNullParamReform(Reform):
        def apply(self):
            root = self.parameters.gov
            if "test_b4_r34_null_param" not in root.children:
                root.add_child(
                    "test_b4_r34_null_param",
                    Parameter(
                        "gov.test_b4_r34_null_param",
                        data={
                            "values": {
                                "2026-01-01": None,
                                "2026-03-01": 994,
                            }
                        },
                    ),
                )
            if "test_b4_r34_adds_list" not in root.children:
                root.add_child(
                    "test_b4_r34_adds_list",
                    Parameter(
                        "gov.test_b4_r34_adds_list",
                        data={
                            "values": {
                                "2026-01-01": [
                                    "taxable_private_pension_income",
                                    "taxable_interest_income",
                                ],
                                "2026-03-01": [
                                    "taxable_private_pension_income",
                                    "taxable_interest_income",
                                    "gov.test_b4_r34_null_param",
                                ],
                            }
                        },
                    ),
                )

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = "gov.test_b4_r34_adds_list"

            self.replace_variable(ssi_unearned_income)

    sim1 = _batch4_sim(
        reform=AzDatedNullParamReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                    "taxable_interest_income": {YEAR: 12_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 3_328.3333
        )
        < 0.02
    )
    del sim1

    # 2 (P2 #2): AZ preserves repeated entries in dated adds lists ($4,156.67).
    class AzRepeatedAddsReform(Reform):
        def apply(self):
            root = self.parameters.gov
            if "test_b4_r34_rep_param" not in root.children:
                root.add_child(
                    "test_b4_r34_rep_param",
                    Parameter(
                        "gov.test_b4_r34_rep_param",
                        data={"values": {"2026-03-01": 994}},
                    ),
                )
            if "test_b4_r34_rep_adds" not in root.children:
                root.add_child(
                    "test_b4_r34_rep_adds",
                    Parameter(
                        "gov.test_b4_r34_rep_adds",
                        data={
                            "values": {
                                "2026-01-01": ["taxable_private_pension_income"],
                                "2026-03-01": [
                                    "taxable_private_pension_income",
                                    "gov.test_b4_r34_rep_param",
                                    "gov.test_b4_r34_rep_param",
                                ],
                            }
                        },
                    ),
                )

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = "gov.test_b4_r34_rep_adds"

            self.replace_variable(ssi_unearned_income)

    sim2 = _batch4_sim(
        reform=AzRepeatedAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 4_156.6667
        )
        < 0.02
    )
    del sim2

    # 3 (P2 #3): AZ counts group-level parameter ONCE per TaxUnit (not once per member).
    class AzGroupParamReform(Reform):
        def apply(self):
            root = self.parameters.gov
            if "test_b4_r34_grp_param" not in root.children:
                root.add_child(
                    "test_b4_r34_grp_param",
                    Parameter(
                        "gov.test_b4_r34_grp_param",
                        data={"values": {"2026-01-01": 994}},
                    ),
                )
            if "test_b4_r34_tu_wrap" not in self.variables:

                class test_b4_r34_tu_wrap(Variable):
                    value_type = float
                    entity = TaxUnit
                    definition_period = MONTH
                    unit = USD
                    label = "TU monthly param wrapper"
                    adds = ["gov.test_b4_r34_grp_param"]

                if self.get_variable(test_b4_r34_tu_wrap.__name__) is None:
                    self.add_variable(test_b4_r34_tu_wrap)
                else:
                    self.update_variable(test_b4_r34_tu_wrap)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = ["taxable_private_pension_income", "test_b4_r34_tu_wrap"]

            self.replace_variable(ssi_unearned_income)

    sim3 = _batch4_sim(
        reform=AzGroupParamReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 18_000},
                },
                "b": {"age": {YEAR: 72}},
            },
            "tax_units": {"tu": {"members": ["a", "b"]}},
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim3.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 2_494.0
        )
        < 0.02
    )
    assert bool(sim3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim3

    # 4 (P2 #4): AZ monthly wrapper abolished from March onward yields $500/mo average and passes.
    class AzMarchAbolishReform(Reform):
        def apply(self):
            if "test_b4_r34_abol_wrap" not in self.variables:

                class test_b4_r34_abol_wrap(Variable):
                    value_type = float
                    entity = Person
                    definition_period = MONTH
                    unit = USD
                    label = "Monthly wrapper abolished March"
                    adds = ["taxable_private_pension_income"]

                if self.get_variable(test_b4_r34_abol_wrap.__name__) is None:
                    self.add_variable(test_b4_r34_abol_wrap)
                else:
                    self.update_variable(test_b4_r34_abol_wrap)
            ab = self.parameters.gov.abolitions
            if "test_b4_r34_abol_wrap" not in ab.children:
                ab.add_child(
                    "test_b4_r34_abol_wrap",
                    Parameter(
                        "gov.abolitions.test_b4_r34_abol_wrap",
                        data={"values": {"2026-01-01": False, "2026-03-01": True}},
                    ),
                )

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "SSI unearned income"
                adds = ["test_b4_r34_abol_wrap"]

            self.replace_variable(ssi_unearned_income)

    sim4 = _batch4_sim(
        reform=AzMarchAbolishReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert (
        abs(
            float(
                sim4.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
            )
            - 500.0
        )
        < 0.02
    )
    assert bool(sim4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim4

    # 5 (P2 #5): NM exact float32 resources ($152,000.125) - $150,000.12 transfer = $2,000.005 -> FAIL.
    sim5 = _batch4_sim(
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 310_000
                    },
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.125},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.12
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim5

    # 6 (P2 #6): NM carried transfer residual under adds=[] ($152,000.02 - $150,000.01 = $2,000.01 -> FAIL).
    class NmEmptyAddsTransferReform(Reform):
        def apply(self):
            class medicaid_ltss_csra_resources_awaiting_transfer(Variable):
                adds = []

            self.update_variable(medicaid_ltss_csra_resources_awaiting_transfer)

    sim6 = _batch4_sim(
        reform=NmEmptyAddsTransferReform,
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False,
                        "2026-02": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 310_000,
                        "2026-02": 310_000,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-01": 152_000.01,
                        "2026-02": 152_000.02,
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-01": 150_000.01
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim6.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
    )
    del sim6

    # 7 (P2 #7): NM direct CSRA override preserves exact cents ($152,000.02 - $150,000.02 = $2,000 -> PASS).
    sim7 = _batch4_sim(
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
                    "medicaid_ltss_csra": {PERIOD: 150_000.02},
                    "medicaid_ltss_countable_resources": {PERIOD: 152_000.02},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert bool(sim7.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim7

    # (8 NM Dec 1989 statutory $30,000 CSRA floor moved to baseline YAML Case 55.)

    # 9 (P2 #9): NM updating January initial flag invalidates warmed February carry-over too.
    sim9 = _batch4_sim(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                    "medicaid_ltss_home_market_value": {
                        "2026-01": 800_000,
                        "2026-02": 800_000,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                    "nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    sim9.set_input(
        "medicaid_ltss_is_initial_eligibility_determination",
        "2026-01",
        np.array([False]),
    )
    assert bool(sim9.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    assert bool(
        sim9.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-02")[0]
    )


def test_batch4_round35_regressions():
    """Verify all 6 Batch 4 Round-35 P2 fixes (AZ duplicate adds, repeated dated interest, Jan-null March abolition, NM exact float32 zero-residual subtraction, NM annual CSRA stock residual, and Holder.set_input cache invalidation)."""
    from policyengine_core.parameters import ParameterNode, Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, YEAR as PE_YEAR, MONTH, USD

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P2 #1): AZ literal adds list with duplicates counts each entry once per occurrence (not count^2).
    class _AzDupAddsReform(Reform):
        def apply(self):
            class az_dup_a(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AZ duplicate adds test variable"
                default_value = 994.0

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = USD
                adds = ["taxable_private_pension_income", "az_dup_a", "az_dup_a"]

            if "az_dup_a" not in self.variables:
                self.add_variable(az_dup_a)
            self.update_variable(ssi_unearned_income)

    sim1 = _batch4_sim(
        reform=_AzDupAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 6_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        2_488.0,
        atol=0.01,
    )
    assert bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim1

    # 2 (P2 #2): AZ repeated dated interest in adds is excluded for every occurrence (yields $2,500 pass).
    class _AzRepDatedInterestReform(Reform):
        def apply(self):
            p_node = Parameter(
                "gov.contrib.az_rep_int_adds",
                data={
                    "values": {
                        "2026-01-01": ["taxable_private_pension_income"],
                        "2026-03-01": [
                            "taxable_private_pension_income",
                            "taxable_interest_income",
                            "taxable_interest_income",
                        ],
                    }
                },
            )
            if "az_rep_int_adds" not in self.parameters.gov.contrib.children:
                self.parameters.gov.contrib.add_child("az_rep_int_adds", p_node)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.contrib.az_rep_int_adds"

            self.update_variable(ssi_unearned_income)

    sim2 = _batch4_sim(
        reform=_AzRepDatedInterestReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 30_000},
                    "taxable_interest_income": {YEAR: 12_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        2_500.0,
        atol=0.01,
    )
    assert bool(sim2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim2

    # 3 (P2 #3): AZ January null followed by March abolition still applies March-Dec abolition ($500 pass).
    class _AzJanNullMarchAbolReform(Reform):
        def apply(self):
            class az_m_pen(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "AZ monthly pension test variable"

                def formula(person, period, parameters):
                    return person("taxable_private_pension_income", period)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = USD
                adds = ["az_m_pen"]

            if "az_m_pen" not in self.variables:
                self.add_variable(az_m_pen)
            self.update_variable(ssi_unearned_income)
            abol_p = Parameter(
                "gov.abolitions.az_m_pen",
                data={
                    "values": {
                        "2026-01-01": None,
                        "2026-03-01": True,
                    }
                },
            )
            if "az_m_pen" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child("az_m_pen", abol_p)

    sim3 = _batch4_sim(
        reform=_AzJanNullMarchAbolReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim3.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        500.0,
        atol=0.01,
    )
    assert bool(sim3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim3

    # 4 (P2 #4): NM exact float32 zero-residual $152,000.140625 - $150,000.14 = $2,000.000625 -> FAIL.
    sim4 = _batch4_sim(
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
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.140625
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.14
                    },
                    "medicaid_ltss_csra": {PERIOD: 162_671.12},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim4

    # 5 (P2 #5): NM annual CSRA override $150,000.02 retains STOCK residual without /12 division -> PASS.
    sim5 = _batch4_sim(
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
                    "medicaid_ltss_csra": {YEAR: 150_000.02},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.02
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert bool(sim5.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim5

    # 6 (P2 #6): Direct Holder.set_input on January initial flag invalidates warmed February carry-over too.
    sim6 = _batch4_sim(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                    "medicaid_ltss_home_market_value": {
                        "2026-01": 800_000,
                        "2026-02": 800_000,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-01": 1.0,
                        "2026-02": 1.0,
                    },
                    "nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert not bool(sim6.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    sim6.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        "2026-01", np.array([False])
    )
    assert bool(sim6.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])


def test_batch4_round36_regressions():
    """Guard all 7 Batch 4 Round-36 P2 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (P2 #1): AZ January abolition + March reactivation -> 10 active months = $3,333.33 -> FAIL.
    class _AzJanAbolMarchReactReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_private_pension_income"]

            self.update_variable(ssi_unearned_income)
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-01-01", value=True
            )
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-03-01", value=False
            )

    sim1 = _batch4_sim(
        reform=_AzJanAbolMarchReactReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 48_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    # March through December contribute 10 × ($48,000 / 12), even with January off.
    assert sim1.calculate("ssi_unearned_income", YEAR)[0] == 40_000
    assert np.isclose(
        float(sim1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        40_000.0 / 12.0,
        atol=0.02,
    )
    assert not bool(sim1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim1
    gc.collect()

    # 2 (P2 #2): AZ period-only MONTH reform on ssi_unearned_income with dated baseline adds param -> $3,333.33 -> FAIL.
    class _AzPeriodOnlyDatedAddsReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.ssa.ssi.income.sources.unearned"

            self.update_variable(ssi_unearned_income)
            self.parameters.gov.ssa.ssi.income.sources.unearned.update(
                start="2026-01-01", value=[]
            )
            self.parameters.gov.ssa.ssi.income.sources.unearned.update(
                start="2026-03-01", value=["taxable_private_pension_income"]
            )

    sim2 = _batch4_sim(
        reform=_AzPeriodOnlyDatedAddsReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 48_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "AZ"}}},
        },
    )
    assert np.isclose(
        float(sim2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]),
        40_000.0 / 12.0,
        atol=0.02,
    )
    assert not bool(sim2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    assert float(
        sim2.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(40_000.0 / 12.0, abs=0.02)
    del sim2
    gc.collect()

    # 4 (P2 #4): NM continuing reformed aggregate medicaid_ltss_countable_resources=$152,000.03 - $150,000.03 = $2,000 -> PASS,
    # even when an unrelated $150,000.02 individual input is also present (Round-37 P2 #2).
    # (Policy-only R36 cases #3 and #5 moved to medicaid_ltss_csra_resource_eligible.yaml Case 53.)
    class _NmReformedAggResReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed aggregate countable resources"

                def formula(person, period, parameters):
                    return np.full(person.count, 152_000.03, dtype=np.float64)

            self.update_variable(medicaid_ltss_countable_resources)

    sim4 = _batch4_sim(
        reform=_NmReformedAggResReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 320_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 150_000.02
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.03
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim4.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    del sim4
    gc.collect()

    # Round-37 P2 #1: Monthly SSI reactivation with formula-based monthly reform (AZ/TN/NM),
    # adds-based monthly reform (TN/NM), and period-only public gross unearned income.
    class _MonthlyFormulaReactivationReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Monthly formula SSI unearned"

                def formula(person, period, parameters):
                    return (
                        person("taxable_private_pension_income", period.this_year)
                        / 12.0
                    )

            self.replace_variable(ssi_unearned_income)
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-01-01", value=True
            )
            self.parameters.gov.abolitions.ssi_unearned_income.update(
                start="2026-03-01", value=False
            )

    for st in ("AZ", "TN", "NM"):
        sim_mf = _batch4_sim(
            reform=_MonthlyFormulaReactivationReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: 48_000},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        # The formula contributes the same ten $4,000 payments as the adds list.
        assert sim_mf.calculate("ssi_unearned_income", YEAR)[0] == 40_000
        assert float(
            sim_mf.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(40_000.0 / 12.0, abs=0.02)
        assert not bool(sim_mf.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        del sim_mf
        gc.collect()

    for st in ("TN", "NM"):
        sim_ma = _batch4_sim(
            reform=_AzJanAbolMarchReactReform,
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "taxable_private_pension_income": {YEAR: 48_000},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            },
        )
        assert float(
            sim_ma.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
        ) == pytest.approx(40_000.0 / 12.0, abs=0.02)
        assert not bool(sim_ma.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        del sim_ma
        gc.collect()

    # 6 & 7 (P2 #6 & #7): Identical named-branch write preserves warmed cache & derived annual entry never deletes explicit Feb override.
    sim6 = _batch4_sim(
        situation={
            "people": {
                "p": {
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
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True
                    },
                    "medicaid_ltss_home_equity_eligible": {"2026-02": False},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    br = sim6.get_branch("r36_ident")
    assert not bool(br.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])
    epoch_before = getattr(br, "_input_epoch", None)
    br.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        "2026-01", np.array([True]), branch_name="r36_ident"
    )
    assert getattr(br, "_input_epoch", None) == epoch_before
    # P2 #7: derived annual cache entry does not delete explicit Feb override on real change.
    he_h = sim6.get_holder("medicaid_ltss_home_equity_eligible")
    he_h.put_in_cache(np.array([True]), "2026", derived=True)
    sim6.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        "2026-01", np.array([False])
    )
    assert not bool(sim6.calculate("medicaid_ltss_home_equity_eligible", "2026-02")[0])


def test_batch4_round38_regressions():
    """Verify all 3 Batch 4 Round-38 P2 fixes (reformed ext spouse, legacy dump lien, scalar identical write)."""
    from policyengine_core.periods import MONTH as PE_MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    # 1 (R38 P2 #1): NM singleton with reform-derived external spouse $152,000.14 recovers exact cent ($2,000 eligible).
    class _NmExtSpouseReform(Reform):
        def apply(self):
            class medicaid_ltss_non_delaware_community_spouse_countable_resources(
                Variable
            ):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                unit = USD
                label = "Reformed external spouse resources"

                def formula(person, period, parameters):
                    return np.full(person.count, 152_000.14, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_non_delaware_community_spouse_countable_resources
            )

    sim_ext = _batch4_sim(
        reform=_NmExtSpouseReform,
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
                    "medicaid_ltss_csra": {PERIOD: 152_000.14},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_ext.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 2 (R38 P2 #2): Legacy dump without home_encumbrances_precision_residual recovers $100,000.73 -> $751,999.9977 <= $752,000 PASS.
    for st in ("AZ", "TN", "NM"):
        sim_leg = _batch4_sim(
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_home_market_value": {PERIOD: 988_728},
                        "medicaid_ltss_home_encumbrances": {PERIOD: 100_000.73},
                        "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                        "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: st}}},
            }
        )
        # Simulate a restored legacy dump that has no precision residual inputs at all.
        sim_leg.get_holder(
            "medicaid_ltss_home_encumbrances_precision_residual"
        ).delete_arrays()
        sim_leg.get_holder(
            "medicaid_ltss_home_market_value_precision_residual"
        ).delete_arrays()
        assert bool(sim_leg.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # 3 (R38 P2 #3): Identical SCALAR True write preserves _input_epoch & warmed cache on writable branch, and still raises on read-only.
    sim_sc = _batch4_sim(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 100_000
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "NM"}}},
        }
    )
    br_s = sim_sc.get_branch("r38_scalar_sim")
    assert float(br_s.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0
    )
    ep_s = getattr(br_s, "_input_epoch", None)
    br_s.set_input("medicaid_ltss_is_initial_eligibility_determination", PERIOD, True)
    assert getattr(br_s, "_input_epoch", None) == ep_s
    assert (
        br_s.get_holder("medicaid_ltss_csra").get_array(PERIOD, "r38_scalar_sim")
        is not None
    )

    br_h = sim_sc.get_branch("r38_scalar_holder")
    assert float(br_h.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        50_000.0
    )
    ep_h = getattr(br_h, "_input_epoch", None)
    br_h.get_holder("medicaid_ltss_is_initial_eligibility_determination").set_input(
        PERIOD, True, branch_name="r38_scalar_holder"
    )
    assert getattr(br_h, "_input_epoch", None) == ep_h
    assert (
        br_h.get_holder("medicaid_ltss_csra").get_array(PERIOD, "r38_scalar_holder")
        is not None
    )

    br_ro = sim_sc.get_branch("r38_ro")
    if hasattr(br_ro, "make_read_only"):
        br_ro.make_read_only()
        with pytest.raises(Exception) as exc_info:
            br_ro.set_input(
                "medicaid_ltss_is_initial_eligibility_determination", PERIOD, True
            )
        assert type(exc_info.value).__name__ == "ReadOnlySimulationError"


def test_batch4_round39_regressions():
    """Verify Batch 4 Round-39 P2 fixes (prior-month spouse residual & stale nonzero lien residual)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P2 #1): June external-spouse $152,000.10 input + July $152,000.14 reform
    # does NOT carry June's residual into July's reformed balance -> $2,000 passes!
    class _ExtSpouseJulyReform(Reform):
        def apply(self):
            class medicaid_ltss_non_delaware_community_spouse_countable_resources(
                Variable
            ):
                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 152_000.14, dtype=np.float64)

            self.update_variable(
                medicaid_ltss_non_delaware_community_spouse_countable_resources
            )

    sim_sp = _batch4_sim(
        reform=_ExtSpouseJulyReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.28
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 0.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-06": 152_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_sp.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 2 (P2 #2): Stale nonzero prior-month lien residual does NOT override July's
    # $100,000.73 lien -> 11/13 * ($988,728 - $100,000.73) = $751,999.997692 <= $752,000 passes!
    for st_code in ("AZ", "TN", "NM"):
        sim_lien = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_home_market_value": {PERIOD: 988_728.0},
                        "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                        "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                        "medicaid_ltss_home_encumbrances": {
                            "2026-06": 100_000.10,
                            PERIOD: 100_000.73,
                        },
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: st_code}}},
            }
        )
        # Simulate legacy/partial dump where only June's lien residual was recorded.
        sim_lien.get_holder(
            "medicaid_ltss_home_encumbrances_precision_residual"
        ).delete_arrays(PERIOD)
        assert bool(
            sim_lien.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
        ), f"Failed stale nonzero lien residual test for {st_code}"


def test_batch4_round40_regressions():
    """Verify Batch 4 Round-40 P2 fixes (CSRA exact period residual matching + None-reform carry-forward, transfer-window stale residual rejection, and home-equity multi-month vs single-month period matching)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P2 #1a): Removing July source residual does NOT let June's $152,000.09 residual attach to July's $152,000.10 (applicant & external-spouse paths).
    for field_name, res_holder_name, own_v, sp_v in (
        (
            "medicaid_ltss_individual_countable_resources",
            "medicaid_ltss_individual_countable_resources_precision_residual",
            {"2026-06": 152_000.09, PERIOD: 152_000.10},
            {PERIOD: 0.0},
        ),
        (
            "medicaid_ltss_non_delaware_community_spouse_countable_resources",
            "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
            {PERIOD: 0.0},
            {"2026-06": 152_000.09, PERIOD: 152_000.10},
        ),
    ):
        sim_stale = _batch4_sim(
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
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            PERIOD: 300_000.18
                        },
                        "medicaid_ltss_individual_countable_resources": own_v,
                        "medicaid_ltss_non_delaware_community_spouse_countable_resources": sp_v,
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
            }
        )
        sim_stale.get_holder(res_holder_name).delete_arrays(PERIOD)
        assert not bool(
            sim_stale.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        ), f"Stale residual leaked on {field_name}"

    # 2 (P2 #1b): July reform returning None falls back to June's $152,000.10 AND preserves June's valid residual!
    class _NoneFallbackSpouseReform(Reform):
        def apply(self):
            class medicaid_ltss_non_delaware_community_spouse_countable_resources(
                Variable
            ):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(
                medicaid_ltss_non_delaware_community_spouse_countable_resources
            )

    sim_none = _batch4_sim(
        reform=_NoneFallbackSpouseReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.20
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 0.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-06": 152_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_none.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 3 (P2 #1c): Transfer-window awaiting transfer (strictly below CSRA cap) rejects stale June residual when July residual is removed.
    sim_tw = _batch4_sim(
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.40
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.095
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-06": 150_000.10,
                        PERIOD: 150_000.09,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_tw.get_holder(
        "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(sim_tw.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])

    # 4 (P2 #2): Home-equity matches complete Period (month:2026-07:2 != 2026-07), rejecting two-month residual when July residual is removed.
    for st_code in ("AZ", "TN", "NM"):
        sim_he = _batch4_sim(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_home_market_value": {PERIOD: 988_728.0},
                        "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                        "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                        "medicaid_ltss_home_encumbrances": {
                            "month:2026-07:2": 100_000.10,
                            PERIOD: 100_000.73,
                        },
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: st_code}}},
            }
        )
        sim_he.get_holder(
            "medicaid_ltss_home_encumbrances_precision_residual"
        ).delete_arrays(PERIOD)
        assert bool(
            sim_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
        ), f"Failed two-month vs one-month residual check for {st_code}"


def test_batch4_round41_regressions():
    """Verify Batch 4 Round-41 Core-integration fixes (Core-exact carry-forward period selection, formula-returned-None detection without float32 equality, and TN declined CSRMA / snapshot / NM prior-award stale residual rejection; AZ burial-interest policy cases live in baseline YAML)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 2 (P2 #2): Core selects June (starts later) over overlapping May-July span for July.
    # (2a) Home equity: $988,728 home, 11/13 share, May-July $100,000.10 lien, June $100,000.73 lien,
    # delete June's residual -> must NOT attach May-July's stale residual (stays eligible at $751,999.997692).
    sim_he_span = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_home_market_value": {PERIOD: 988_728.0},
                    "medicaid_ltss_home_ownership_share_numerator": {PERIOD: 11},
                    "medicaid_ltss_home_ownership_share_denominator": {PERIOD: 13},
                    "medicaid_ltss_home_encumbrances": {
                        "month:2026-05:3": 100_000.10,
                        "2026-06": 100_000.73,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AZ"}}},
        }
    )
    sim_he_span.get_holder(
        "medicaid_ltss_home_encumbrances_precision_residual"
    ).delete_arrays("2026-06")
    assert bool(sim_he_span.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    del sim_he_span

    # (2b) CSRA applicant, external-spouse, and transfer-window paths: May-July vs June.
    for res_holder_name, own_v, sp_v in (
        (
            "medicaid_ltss_individual_countable_resources_precision_residual",
            {"month:2026-05:3": 152_000.09, "2026-06": 152_000.10},
            {PERIOD: 0.0},
        ),
        (
            "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
            {PERIOD: 0.0},
            {"month:2026-05:3": 152_000.09, "2026-06": 152_000.10},
        ),
    ):
        sim_csra_span = _batch4_sim(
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
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            PERIOD: 300_000.18
                        },
                        "medicaid_ltss_individual_countable_resources": own_v,
                        "medicaid_ltss_non_delaware_community_spouse_countable_resources": sp_v,
                    }
                },
                "marital_units": {"m1": {"members": ["a"]}},
                "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
            }
        )
        sim_csra_span.get_holder(res_holder_name).delete_arrays("2026-06")
        assert not bool(
            sim_csra_span.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
        )

    sim_tw_span = _batch4_sim(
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.40
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.095
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "month:2026-05:3": 150_000.10,
                        "2026-06": 150_000.09,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_tw_span.get_holder(
        "medicaid_ltss_csra_resources_awaiting_transfer_precision_residual"
    ).delete_arrays("2026-06")
    assert not bool(
        sim_tw_span.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_tw_span

    # 3 (P2 #3): Distinguish exact-float32 formula output ($152,000.09375) from None-returning reform.
    class _ExactF32FormulaReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_resources(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return 152_000.09375

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_f32_formula = _batch4_sim(
        reform=_ExactF32FormulaReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.18
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 152_000.09
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_f32_formula.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_f32_formula

    class _NoneAggregateResourceReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_countable_resources)

    sim_agg_none = _batch4_sim(
        reform=_NoneAggregateResourceReform,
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 300_000.18
                    },
                    "medicaid_ltss_countable_resources": {"2026-06": 152_000.09},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(
        sim_agg_none.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_agg_none

    # 4 (P2 #4): TN declined CSRMA, initial resource snapshot, and NM prior CSRA award reject stale June residuals.
    sim_tn_dec = _batch4_sim(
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 320_000.0
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 11_999.88},
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 10_000.0
                    },
                    "tn_medicaid_ltss_declined_csrma": {
                        "2026-06": 150_000.12,
                        PERIOD: 150_000.13,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "TN"}}},
        }
    )
    sim_tn_dec.get_holder(
        "tn_medicaid_ltss_declined_csrma_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(
        sim_tn_dec.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_tn_dec

    sim_snap = _batch4_sim(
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
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 300_000.20,
                        PERIOD: 300_000.18,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_snap.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(
        sim_snap.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_snap

    sim_nm_prior = _batch4_sim(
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
                    "nm_medicaid_ltss_prior_csra_award": {
                        "2026-06": 150_000.10,
                        PERIOD: 150_000.09,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.10
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        PERIOD: 150_000.10
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_nm_prior.get_holder(
        "nm_medicaid_ltss_prior_csra_award_precision_residual"
    ).delete_arrays(PERIOD)
    assert not bool(
        sim_nm_prior.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch4_round42_regressions():
    """Verify all 6 Batch 4 Round-42 fixes (1 P1 + 5 P2)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Established NM prior CSRA ($150,000 in Dec 2025) does NOT uprate across the calendar-year boundary.
    sim_nm_yr = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 75, YEAR: 76},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {"2025-12": 150_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-01": 155_000.0
                    },
                    "medicaid_ltss_csra_resources_awaiting_transfer": {
                        "2026-01": 154_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}
            },
        }
    )
    assert np.isclose(
        float(sim_nm_yr.calculate("nm_medicaid_ltss_prior_csra_award", "2026-01")[0]),
        150_000.0,
    )
    assert not bool(
        sim_nm_yr.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0]
    )

    # P2 #3: Core uprating precedence picks June ($152,000.10) over July-August span ($152,000.09);
    # deleting June's residual MUST NOT pair July-August's residual with June's value!
    sim_up_prec = _batch4_sim(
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
                    "medicaid_ltss_csra": {PERIOD: 150_000.09},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 152_000.10,
                        "month:2026-07:2": 152_000.09,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    sim_up_prec.get_holder(
        "medicaid_ltss_individual_countable_resources_precision_residual"
    ).delete_arrays("2026-06")
    assert not bool(
        sim_up_prec.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P2 #4: Carried direct CSRA under July None-returning reform reads June's stored residual ($150,000.09),
    # so $152,000.09375 FAILS the $152,000.09 limit!
    class _CsraNoneJulyReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_csra)

    sim_csra_carry = _batch4_sim(
        reform=_CsraNoneJulyReform,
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
                    "medicaid_ltss_csra": {"2026-06": 150_000.09},
                    "medicaid_ltss_individual_countable_resources": {
                        PERIOD: 152_000.09375
                    },
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_csra_carry.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )

    # P2 #5: Mixed defined_for mask on July None-returning reform applies June carried residual ONLY
    # to defined_for=True person and keeps exact default_value ($152,000.09375) for masked person!
    class _ResDefinedForNoneReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_blind"
                default_value = 152_000.09375
                label = "Blind-only None reform"

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.replace_variable(medicaid_ltss_countable_resources)

    sim_df_mix = _batch4_sim(
        reform=_ResDefinedForNoneReform,
        situation={
            "people": {
                "active_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 150_000.09},
                    "medicaid_ltss_countable_resources": {"2026-06": 152_000.09},
                },
                "masked_not_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 150_000.09},
                    "medicaid_ltss_countable_resources": {"2026-06": 152_000.09},
                },
            },
            "marital_units": {
                "m1": {"members": ["active_blind"]},
                "m2": {"members": ["masked_not_blind"]},
            },
            "households": {
                "h1": {"members": ["active_blind"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["masked_not_blind"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    assert list(
        sim_df_mix.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
            bool
        )
    ) == [True, False]

    # P2 #6: Active July reform returning exact float32 ($125,000.0234375) is NOT cent-rounded to $125,000.02!
    class _ExactReformOut(Reform):
        def apply(self):
            class medicaid_ltss_countable_resources(Variable):
                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 125_000.0234375, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_resources)

    sim_exact_ref = _batch4_sim(
        reform=_ExactReformOut,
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
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_countable_resources": {"2026-06": 125_000.02},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert not bool(
        sim_exact_ref.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch4_round43_regressions():
    """Verify all 7 Batch 4 Round-43 code fixes (NM preserved snapshot at p_in, per-applicant NM prior award, uprating precision flat & non-unit, future residual isolation, 2-person MU spouse precision mask, input-only defined_for masking, and abolished-input residual suppression)."""
    from policyengine_core import periods as pe_p
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH

    YEAR = "2026"
    PERIOD = "2026-07"

    # (P1 #1 Dec 2025 preserved NM award moved to baseline YAML Case 55.)

    # P1 #2: Second applicant's 2026-01 NM prior award does not erase Applicant A's 2025-12 exact-cent award.
    sit_nm_2p = {
        "people": {
            "a": {
                "age": {"2025": 74, "2026": 75},
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-01": False
                },
                "nm_medicaid_ltss_prior_csra_award": {"2025-12": 147_500.09},
                "medicaid_ltss_individual_countable_resources": {"2026-01": 149_500.09},
                "medicaid_ltss_csra_resources_awaiting_transfer": {
                    "2026-01": 147_500.09
                },
            },
            "b": {
                "age": {"2025": 74, "2026": 75},
                "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-01": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                "medicaid_ltss_has_community_spouse": {"2026-01": True},
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2026-01": False
                },
                "nm_medicaid_ltss_prior_csra_award": {"2026-01": 100_000.0},
                "medicaid_ltss_individual_countable_resources": {"2026-01": 102_000.0},
                "medicaid_ltss_csra_resources_awaiting_transfer": {
                    "2026-01": 100_000.0
                },
            },
        },
        "marital_units": {
            "m1": {"members": ["a"]},
            "m2": {"members": ["b"]},
        },
        "households": {
            "h1": {"members": ["a"], "state_code": {"2025": "NM", "2026": "NM"}},
            "h2": {"members": ["b"], "state_code": {"2025": "NM", "2026": "NM"}},
        },
    }
    sim_nm_2p = _batch4_sim(situation=sit_nm_2p)
    assert list(
        sim_nm_2p.calculate("medicaid_ltss_csra_resource_eligible", "2026-01").astype(
            bool
        )
    ) == [True, True]
    del sim_nm_2p
    sim_nm_2p_over = _batch4_sim(situation=sit_nm_2p)
    sim_nm_2p_over.set_input(
        "medicaid_ltss_individual_countable_resources",
        "2026-01",
        [149_500.10, 102_000.0],
    )
    assert list(
        sim_nm_2p_over.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-01"
        ).astype(bool)
    ) == [False, True]
    del sim_nm_2p_over

    # P2 #1a & #1b: Uprating precision (flat index across years keeps residual; 1.02 factor scales exact value).
    class _FlatAndGrowingUprateReform(Reform):
        def apply(self):
            self.parameters.calibration.gov.irs.soi.farm_income.update(
                start="2025-01-01", value=1.0
            )
            self.parameters.calibration.gov.irs.soi.farm_income.update(
                start="2026-07-01", value=1.02
            )
            # An input that uprates by a national total uprates by its
            # per-capita series (total over population), so hold population
            # flat to keep the index at exactly 1.0, then 1.02.
            self.parameters.calibration.gov.census.populations.total.update(
                start="2025-01-01", value=350_000_000
            )

            class medicaid_ltss_individual_countable_resources(Variable):
                uprating = "calibration.gov.irs.soi.farm_income"

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_up = _batch4_sim(
        reform=_FlatAndGrowingUprateReform,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, "2026": 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, "2026": True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-07": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True,
                        "2026-07": True,
                    },
                    "medicaid_ltss_csra": {
                        "2026-01": 148_000.09,
                        "2026-07": 151_000.09,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 150_000.09
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "NM", "2026": "NM"}}
            },
        },
    )
    # 2026-01: flat index (1.0) across years -> $150,000.09 <= $148,000.09 + $2,000 -> PASS!
    assert bool(sim_up.calculate("medicaid_ltss_csra_resource_eligible", "2026-01")[0])
    # 2026-07: uprated by 1.02 -> $150,000.09 * 1.02 = $153,000.0918 > $151,000.09 + $2,000 = $153,000.09 -> FAIL!
    assert not bool(
        sim_up.calculate("medicaid_ltss_csra_resource_eligible", "2026-07")[0]
    )
    del sim_up

    # P2 #2: Future August residual does NOT change July's legacy exact float32 ($125,000.0234375) eligibility.
    base_p2_sit = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_csra": {PERIOD: 123_000.02},
            }
        },
        "marital_units": {"m": {"members": ["a"]}},
        "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
    }
    sim_jul_only = _batch4_sim(situation=base_p2_sit)
    sim_jul_only.get_holder("medicaid_ltss_countable_resources").set_input(
        pe_p.period(PERIOD), np.array([125_000.0234375], dtype=np.float32)
    )
    # Remove July residual to simulate a true legacy restored dump lacking a July residual holder.
    sim_jul_only.get_holder(
        "medicaid_ltss_countable_resources_precision_residual"
    ).delete_arrays(pe_p.period(PERIOD))
    assert (
        pe_p.period(PERIOD)
        not in sim_jul_only.get_holder(
            "medicaid_ltss_countable_resources_precision_residual"
        ).get_input_periods()
    )
    assert not bool(
        sim_jul_only.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_jul_only
    sim_jul_aug = _batch4_sim(situation=base_p2_sit)
    sim_jul_aug.get_holder("medicaid_ltss_countable_resources").set_input(
        pe_p.period(PERIOD), np.array([125_000.0234375], dtype=np.float32)
    )
    sim_jul_aug.get_holder(
        "medicaid_ltss_countable_resources_precision_residual"
    ).delete_arrays(pe_p.period(PERIOD))
    sim_jul_aug.set_input("medicaid_ltss_countable_resources", "2026-08", [100_000.09])
    res_in_ps_aug = set(
        sim_jul_aug.get_holder(
            "medicaid_ltss_countable_resources_precision_residual"
        ).get_input_periods()
    )
    assert pe_p.period(PERIOD) not in res_in_ps_aug
    assert pe_p.period("2026-08") in res_in_ps_aug
    assert not bool(
        sim_jul_aug.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_jul_aug

    # P2 #3: Represented-spouse 2-person MU maps spouse's precision mask onto the spouse row.
    class _SpouseOnlyMaskReform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_resources(Variable):
                defined_for = "is_blind"

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_sp_mask = _batch4_sim(
        reform=_SpouseOnlyMaskReform,
        situation={
            "people": {
                "applicant": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_individual_countable_resources": {"2026-06": 0.0},
                },
                "spouse": {
                    "age": {YEAR: 73},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "UNKNOWN"},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 125_000.02
                    },
                },
            },
            "marital_units": {"m": {"members": ["applicant", "spouse"]}},
            "households": {
                "h": {"members": ["applicant", "spouse"], "state_code": {YEAR: "NM"}}
            },
        },
    )
    # Spouse has is_blind=False -> default 0 -> total $0 <= $125,000.02; now test reverse (applicant False, spouse True with exact float32 default via reform)!
    assert bool(
        sim_sp_mask.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_sp_mask

    class _SpouseDefaultFloat32Reform(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_resources(Variable):
                defined_for = "is_blind"
                default_value = 125_000.0234375

                def formula_2026_07_01(person, period, parameters):
                    return None

            self.update_variable(medicaid_ltss_individual_countable_resources)

    sim_sp_f32 = _batch4_sim(
        reform=_SpouseDefaultFloat32Reform,
        situation={
            "people": {
                "applicant": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "medicaid_ltss_csra": {PERIOD: 123_000.02},
                    "medicaid_ltss_individual_countable_resources": {"2026-06": 0.0},
                },
                "spouse": {
                    "age": {YEAR: 73},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "UNKNOWN"},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 125_000.02
                    },
                },
            },
            "marital_units": {"m": {"members": ["applicant", "spouse"]}},
            "households": {
                "h": {"members": ["applicant", "spouse"], "state_code": {YEAR: "NM"}}
            },
        },
    )
    # Spouse has is_blind=False -> default $125,000.0234375 (exact f32, NOT cent-rounded to .02!) > $125,000.02 -> FAIL!
    assert not bool(
        sim_sp_f32.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    del sim_sp_f32

    # P2 #4: Input-only defined_for reform (no formula!) masks residual for NM home equity.
    # Use default_value = float(np.float32(150_000.02)) == 150_000.015625 so b's raw float32 matches
    # the carried June input; only defined_for masking rejects June's +0.004375 residual so
    # $902,000.02 - $150,000.015625 = $752,000.004375 > $752,000 (FAIL).
    class _InputOnlyDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_home_encumbrances(Variable):
                defined_for = "is_blind"
                default_value = 150_000.015625

            self.update_variable(medicaid_ltss_home_encumbrances)

    sim_he_df = _batch4_sim(
        reform=_InputOnlyDefinedForReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                    "medicaid_ltss_home_encumbrances": {"2026-06": 150_000.02},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_blind": {YEAR: False},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                    "medicaid_ltss_home_encumbrances": {"2026-06": 150_000.02},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    # a (is_blind=True) carries $150,000.02 -> net $752,000.00 <= $752,000 (PASS);
    # b (is_blind=False) gets exact float32 default $150,000.015625 -> net $752,000.004375 > $752,000 (FAIL).
    assert list(
        sim_he_df.calculate("medicaid_ltss_home_equity_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_he_df

    # P2 #5: Abolished/neutralized input ignores stored residual and uses Core's exact default.
    class _AbolishEncReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            class medicaid_ltss_home_encumbrances(Variable):
                default_value = 150_000.0

            self.update_variable(medicaid_ltss_home_encumbrances)
            if (
                "medicaid_ltss_home_encumbrances"
                not in self.parameters.gov.abolitions.children
            ):
                ab_param = Parameter(
                    "gov.abolitions.medicaid_ltss_home_encumbrances",
                    data={"values": {"2026-01-01": True}},
                )
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_home_encumbrances", ab_param
                )
            else:
                self.parameters.gov.abolitions.medicaid_ltss_home_encumbrances.update(
                    start="2026-01-01", value=True
                )

    sim_he_ab = _batch4_sim(
        reform=_AbolishEncReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.01},
                    "medicaid_ltss_home_encumbrances": {"2026-07": 150_000.02},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.01},
                    "medicaid_ltss_home_encumbrances": {"2026-07": 150_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "NM"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "NM"}},
            },
        },
    )
    # With encumbrances abolished -> exact default $150,000.00 for BOTH rows; net equity = $752,000.01 > $752,000 -> BOTH FAIL!
    assert list(
        sim_he_ab.calculate("medicaid_ltss_home_equity_eligible", PERIOD).astype(bool)
    ) == [False, False]


def test_batch4_round44_regressions():
    """Verify all 6 Batch 4 Round-44 code fixes (per-applicant historical CSRA snapshot
    presence, explicit -1 prior-award reset, same-start span vs exact-month precedence,
    exact Fraction non-unit uprating on home equity, adds/subtracts precision probe, and
    abolished spouse aggregate ignoring leaf residual)."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, Person, Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Historical CSRA snapshot selection is isolated per applicant (unrelated December
    # snapshot does not collapse applicant A's January $100,000 snapshot to padded $0 / $31,584).
    def _run_nm_snap(include_b):
        people = {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                "medicaid_ltss_setting": {
                    "2025-12": "INSTITUTIONAL",
                    "2026-01": "INSTITUTIONAL",
                    "2026-02": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {
                    "2025-12": "NONE",
                    "2026-01": "NONE",
                    "2026-02": "NONE",
                },
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2025-12": 1,
                    "2026-01": 1,
                    "2026-02": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2025-12": True,
                    "2026-01": True,
                    "2026-02": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2025-12": True,
                    "2026-02": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2025-12": 100_000.0
                },
            }
        }
        mus = {"m1": {"members": ["a"]}}
        hhs = {"h1": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}}
        if include_b:
            people["b"] = {
                "age": {YEAR: 74},
                "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                "medicaid_ltss_setting": {
                    "2025-12": "INSTITUTIONAL",
                    "2026-02": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2025-12": "NONE", "2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2025-12": 1,
                    "2026-02": 1,
                },
                "medicaid_ltss_has_community_spouse": {
                    "2025-12": True,
                    "2026-02": True,
                },
                "medicaid_ltss_is_initial_eligibility_determination": {
                    "2025-12": True,
                    "2026-02": False,
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-01": 0.0
                },
            }
            mus["m2"] = {"members": ["b"]}
            hhs["h2"] = {
                "members": ["b"],
                "state_code": {"2025": "NM", YEAR: "NM"},
            }
        sim = _batch4_sim(
            situation={"people": people, "marital_units": mus, "households": hhs}
        )
        return float(sim.calculate("medicaid_ltss_csra", "2026-02")[0])

    assert _run_nm_snap(False) == pytest.approx(50_000.0)
    assert _run_nm_snap(True) == pytest.approx(50_000.0)

    # (Explicit $0 snapshot in 2025-12 moved to baseline YAML Case 55.)

    # P1 #2: Explicit -1 in February clears a December $150,000 override and selects January's automatic $100,000 award.
    sim_reset = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2025-12": "NONE",
                        "2026-01": "NONE",
                        "2026-02": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                        "2026-02": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": True,
                        "2026-02": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-01": 200_000.0
                    },
                    "nm_medicaid_ltss_prior_csra_award": {
                        "2025-12": 150_000.0,
                        "2026-02": -1.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}
            },
        }
    )
    assert float(
        sim_reset.calculate("medicaid_ltss_csra", "2026-02")[0]
    ) == pytest.approx(100_000.0)

    # P2 #3: Exact-month award ($40,000 in 2026-01) beats same-start multi-month span ($90,000 in month:2026-01:2).
    sim_span = _batch4_sim(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-01": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-01": False
                    },
                    "nm_medicaid_ltss_prior_csra_award": {
                        "2026-01": 40_000.0,
                        "month:2026-01:2": 90_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        }
    )
    assert float(
        sim_span.calculate("medicaid_ltss_csra", "2026-01")[0]
    ) == pytest.approx(40_000.0)

    # P2 #4: Non-unit uprating ($900,000.50 * 1.02 - $166,000.51 = exact $752,000.00) passes NM home equity.
    class _ExactFracUpratingReform(Reform):
        def apply(self):
            if "test_ltss_he_uprate_idx" not in self.parameters.gov.children:
                idx_param = Parameter(
                    "gov.test_ltss_he_uprate_idx",
                    data={"values": {"2025-01-01": 1.0, "2026-01-01": 1.02}},
                )
                self.parameters.gov.add_child("test_ltss_he_uprate_idx", idx_param)

            class medicaid_ltss_home_market_value(Variable):
                uprating = "gov.test_ltss_he_uprate_idx"

            self.update_variable(medicaid_ltss_home_market_value)

    sim_up_he = _batch4_sim(
        reform=_ExactFracUpratingReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {"2025-07": 900_000.50},
                    "medicaid_ltss_home_encumbrances": {PERIOD: 166_000.51},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "NM", YEAR: "NM"}}
            },
        },
    )
    assert bool(sim_up_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # P2 #5: adds-only reform supplying $150,000.02 lien passes a $902,000.02 home at the $752,000 limit.
    class _AddsLienReform(Reform):
        def apply(self):
            class _test_ltss_exact_lien(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "Test exact lien"
                default_value = 0.0

                def formula(person, period, parameters):
                    return np.full(person.count, 150_000.02, dtype=np.float64)

            if "_test_ltss_exact_lien" not in self.variables:
                self.add_variable(_test_ltss_exact_lien)

            class medicaid_ltss_home_encumbrances(Variable):
                adds = ["_test_ltss_exact_lien"]

            self.update_variable(medicaid_ltss_home_encumbrances)

    sim_adds_he = _batch4_sim(
        reform=_AddsLienReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                    "medicaid_ltss_home_market_value": {PERIOD: 902_000.02},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "NM"}}},
        },
    )
    assert bool(sim_adds_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])

    # P2 #6: Abolished spouse aggregate returns exact $125,000.0234375 default without inheriting external leaf residual.
    class _AbolishSpouseAggReform(Reform):
        def apply(self):
            class medicaid_ltss_community_spouse_countable_resources(Variable):
                default_value = 125_000.0234375

            self.update_variable(medicaid_ltss_community_spouse_countable_resources)
            if (
                "medicaid_ltss_community_spouse_countable_resources"
                not in self.parameters.gov.abolitions.children
            ):
                ab_p = Parameter(
                    "gov.abolitions.medicaid_ltss_community_spouse_countable_resources",
                    data={"values": {"2026-01-01": True}},
                )
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_community_spouse_countable_resources", ab_p
                )
            else:
                self.parameters.gov.abolitions.medicaid_ltss_community_spouse_countable_resources.update(
                    start="2026-01-01", value=True
                )

    sim_sp_ab = _batch4_sim(
        reform=_AbolishSpouseAggReform,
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
    # Ceiling = $2,000 + $123,000.02 = $125,000.02; abolished spouse aggregate returns exact $125,000.0234375 -> FAIL!
    assert not bool(
        sim_sp_ab.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
