"""Invariant and regression tests for Batch 8 (WY, VA, PA) institutional Medicaid LTSS financial screens."""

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


def test_batch8_round29_regressions():
    """Verify all 5 Batch 8 Round-29 P2 fixes."""
    from policyengine_core.parameters import Parameter
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Parameter-backed monthly alias dropping interest in July must only
    # deduct Jan-Jun interest (not Aug-Dec) -> PA balance $2,590 > $2,550 -> False.
    class _ParamDropJulR29(Reform):
        def apply(self):
            def _add_p(parameters):
                if "r29_mo_alias_srcs" not in parameters.gov.children:
                    parameters.gov.add_child(
                        "r29_mo_alias_srcs",
                        Parameter(
                            "gov.r29_mo_alias_srcs",
                            data={
                                "values": {
                                    "2026-01-01": ["taxable_interest_income"],
                                    "2026-07-01": [],
                                }
                            },
                        ),
                    )
                return parameters

            self.modify_parameters(_add_p)

            class r29_param_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.r29_mo_alias_srcs"
                label = "R29 param monthly alias"

            if "r29_param_mo_alias" not in self.variables:
                self.add_variable(r29_param_mo_alias)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_param_mo_alias"]
                label = "SSI unearned R29 P2 #1"

            self.replace_variable(ssi_unearned_income)

    sim_r29_1 = Simulation(
        reform=_ParamDropJulR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 37_080.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "r29_param_mo_alias": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_640.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r29_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #2: $373 annual interest + July $0 monthly alias override + $2,555 care ->
    # exact float64 gross and exclusion match to $2,550.00 -> True.
    class _MoIntAliasR29(Reform):
        def apply(self):
            class r29_mo_int(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_interest_income"]
                label = "R29 monthly interest alias"

            if "r29_mo_int" not in self.variables:
                self.add_variable(r29_mo_int)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_mo_int"]
                label = "SSI unearned R29 P2 #2"

            self.replace_variable(ssi_unearned_income)

    sim_r29_2 = Simulation(
        reform=_MoIntAliasR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 373.0},
                    "r29_mo_int": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r29_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #3: $372 annual combined alias minus $240 annual dividend subtraction ->
    # net +$11/mo investment contribution with $0 monthly reports -> balance $2,580 -> False.
    class _SignedCombDivSubR29(Reform):
        def apply(self):
            class r29_comb_alias(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_interest_income", "ordinary_dividend_income"]
                label = "R29 combined alias"

            if "r29_comb_alias" not in self.variables:
                self.add_variable(r29_comb_alias)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_comb_alias"]
                subtracts = ["ordinary_dividend_income"]
                label = "SSI unearned R29 P2 #3"

            self.replace_variable(ssi_unearned_income)

    sim_r29_3 = Simulation(
        reform=_SignedCombDivSubR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r29_comb_alias": {YEAR: 372.0},
                    "ordinary_dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 0.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r29_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #4: Explicit $3,000/mo QIT-adjusted unearned replacement must NOT deduct $31/mo annual alias.
    class _QitFixed3000R29(Reform):
        def apply(self):
            class r29_comb_qit(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_interest_income", "ordinary_dividend_income"]
                label = "R29 combined qit alias"

            if "r29_comb_qit" not in self.variables:
                self.add_variable(r29_comb_qit)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r29_comb_qit"]
                label = "SSI unearned R29 P2 #4"

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $3,000 QIT unearned R29"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.replace_variable(ssi_unearned_income)
            self.replace_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_r29_4 = Simulation(
        reform=_QitFixed3000R29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "r29_comb_qit": {YEAR: 372.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 0.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r29_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P2 #5: Multi-month setting span month:2026-06:2 must NOT raise ValueError in PA replay.
    sim_r29_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert bool(sim_r29_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round30_regressions():
    """Verify all 8 Batch 8 Round-30 P2 fixes."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Midyear monthly parameter-backed alias switching from interest -> unemployment in July
    # must NOT be classified as pure interest (balance $2,610 > $2,550 -> False).
    class _MidyearSwitchR30(Reform):
        def apply(self):
            class r30_mo_switch(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.ssa.ssi.income.sources.unearned"
                label = "R30 midyear switch alias"

            if "r30_mo_switch" not in self.variables:
                self.add_variable(r30_mo_switch)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_mo_switch"]
                label = "SSI unearned R30 P2 #1"

            self.replace_variable(ssi_unearned_income)
            self.modify_parameters(
                lambda params: (
                    params.gov.ssa.ssi.income.sources.unearned.update(
                        start="2026-01-01", value=["taxable_interest_income"]
                    ),
                    params.gov.ssa.ssi.income.sources.unearned.update(
                        start="2026-07-01", value=["unemployment_compensation"]
                    ),
                    params,
                )[-1]
            )

    sim_1 = Simulation(
        reform=_MidyearSwitchR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "unemployment_compensation": {YEAR: 240.0},
                    "r30_mo_switch": {"2026-06": 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1

    # P2 #2: Nested monthly alias with $374 interest + July $0 override + $2,555 care -> exact $2,550 -> True.
    class _NestedMoAliasR30(Reform):
        def apply(self):
            class r30_inner(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_interest_income"]
                label = "R30 inner monthly alias"

            class r30_outer(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["r30_inner"]
                label = "R30 outer monthly alias"

            if "r30_inner" not in self.variables:
                self.add_variable(r30_inner)
            if "r30_outer" not in self.variables:
                self.add_variable(r30_outer)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_outer"]
                label = "SSI unearned R30 P2 #2"

            self.replace_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_NestedMoAliasR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 374.0},
                    "r30_outer": {"2026-07": 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2

    # P2 #3: Repeated taxable_interest_income in monthly alias excludes BOTH copies -> exact $2,550 -> True.
    class _RepeatedMoTermR30(Reform):
        def apply(self):
            class r30_dup(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = ["taxable_interest_income", "taxable_interest_income"]
                label = "R30 repeated monthly term"

            if "r30_dup" not in self.variables:
                self.add_variable(r30_dup)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_dup"]
                label = "SSI unearned R30 P2 #3"

            self.replace_variable(ssi_unearned_income)

    sim_3 = Simulation(
        reform=_RepeatedMoTermR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3

    # P2 #4: Fixed $3,000/mo QIT replacement with ordinary annual $372 taxable interest & $2,550 care -> False.
    class _QitFixedOrdinaryIntR30(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $3,000 QIT unearned R30 P2 #4"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_4 = Simulation(
        reform=_QitFixedOrdinaryIntR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4

    # P2 #5: Separate applicant's direct July QIT input must NOT deny another applicant's annual alias.
    class _CombAliasRowIsoR30(Reform):
        def apply(self):
            class r30_comb_iso(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_interest_income", "ordinary_dividend_income"]
                label = "R30 combined alias iso"

            if "r30_comb_iso" not in self.variables:
                self.add_variable(r30_comb_iso)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "r30_comb_iso"]
                label = "SSI unearned R30 P2 #5"

            self.replace_variable(ssi_unearned_income)

    sim_5 = Simulation(
        reform=_CombAliasRowIsoR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r30_comb_iso": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    assert list(
        sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_5

    # P2 #6: Separate signed annual dividend subtraction (-$240) with monthly interest $31 / div $0
    # yields $11/mo net exclusion (balance $2,550.06 > $2,550 -> False).
    class _SeparateSignedSubR30(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                adds = ["taxable_private_pension_income", "taxable_interest_income"]
                subtracts = ["ordinary_dividend_income"]
                label = "SSI unearned R30 P2 #6"

            self.replace_variable(ssi_unearned_income)

    sim_6 = Simulation(
        reform=_SeparateSignedSubR30,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "ordinary_dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 31.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_6.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_6

    # P2 #7 & #8: PA multi-month readmission span (month:2026-09:2) restores care projections,
    # while pre-window acute hospital span (month:2026-05:2) keeps discharged status -> False.
    sim_7 = Simulation(
        situation={
            "people": {
                "readmit_span": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "HCBS",
                        "month:2026-09:2": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
                "pre_hosp_span": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-04": "HCBS",
                        "month:2026-05:2": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-05:2": True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["readmit_span"]},
                "m2": {"members": ["pre_hosp_span"]},
            },
            "households": {
                "h1": {"members": ["readmit_span"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["pre_hosp_span"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert list(
        sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    del sim_7
    # Also test pre-window discharge + acute span with NO explicit July setting (carried from June) -> False!
    sim_8 = Simulation(
        situation={
            "people": {
                "pre_hosp_carried": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-04": "HCBS",
                        "month:2026-05:2": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-05:2": True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["pre_hosp_carried"]}},
            "households": {
                "h": {"members": ["pre_hosp_carried"], "state_code": {YEAR: "PA"}}
            },
        }
    )
    assert not bool(sim_8.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round31_regressions():
    """Verify all 7 Batch 8 Round-31 P2 findings (neutralized monthly alias,
    annual STOCK inside monthly alias, delegating QIT reform returning baseline,
    PA hospital span overridden by exact July False, PA readmission isolation
    across applicants, nested monthly->annual float64 alias precision, and
    signed offset with only one monthly report)."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1. Neutralized monthly child inside monthly alias must evaluate to $0, not +$60/mo.
    class _NeutralizedMonthlyChildR31(Reform):
        def apply(self):
            class r31_neut_child(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 neutralized monthly child"
                adds = ["pension_income"]

            class r31_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 monthly alias with neutralized child"
                adds = ["interest_income", "r31_neut_child"]

            if "r31_neut_child" not in self.variables:
                self.add_variable(r31_neut_child)
            if "r31_mo_alias" not in self.variables:
                self.add_variable(r31_mo_alias)
            self.neutralize_variable("r31_neut_child")

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r31_mo_alias"]

            self.update_variable(ssi_unearned_income)

    sim_1 = Simulation(
        reform=_NeutralizedMonthlyChildR31,
        situation={
            "people": {
                "pa_neut": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "pension_income": {YEAR: 720.0},
                    "interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_neut"]}},
            "households": {"h": {"members": ["pa_neut"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1

    # 2. Annual STOCK inside a monthly alias must NOT be divided by 12.
    class _AnnualStockInMonthlyAliasR31(Reform):
        def apply(self):
            class r31_ann_stock(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "R31 annual stock"

            class r31_mo_stock_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 monthly alias adding annual stock"
                adds = ["r31_ann_stock"]

            if "r31_ann_stock" not in self.variables:
                self.add_variable(r31_ann_stock)
            if "r31_mo_stock_alias" not in self.variables:
                self.add_variable(r31_mo_stock_alias)

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r31_mo_stock_alias"]

            self.update_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_AnnualStockInMonthlyAliasR31,
        situation={
            "people": {
                "pa_stock": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "r31_ann_stock": {YEAR: 60.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_stock"]}},
            "households": {"h": {"members": ["pa_stock"], "state_code": {YEAR: "PA"}}},
        },
    )
    # 3000 + 60 = 3060 - 20 - 2555 = 485 * 6 = 2910 > 2550 -> False.
    assert not bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2

    # 3. Delegating QIT unearned reform returning baseline $3,031 still excludes $31 interest.
    class _DelegatingQitUnearnedR31(Reform):
        def apply(self):
            base_q = self.variables["medicaid_ltss_qit_adjusted_unearned_income"]
            base_fn = base_q.get_formula("2026-07")

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                def formula(person, period, parameters):
                    return base_fn(person, period, parameters)

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_3 = Simulation(
        reform=_DelegatingQitUnearnedR31,
        situation={
            "people": {
                "pa_qit_del": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_qit_del"]}},
            "households": {
                "h": {"members": ["pa_qit_del"], "state_code": {YEAR: "PA"}}
            },
        },
    )
    assert bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3

    # 4. PA June-July hospital span overridden by exact July False keeps July NF care costs.
    sim_4 = Simulation(
        situation={
            "people": {
                "pa_hosp_ov": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {
                        "month:2026-06:2": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_hosp_ov"]}},
            "households": {
                "h": {"members": ["pa_hosp_ov"], "state_code": {YEAR: "PA"}}
            },
        }
    )
    # 3000 - 20 - 2600 = 380 * 6 = 2280 <= 2550 -> True.
    assert bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4

    # 5. PA readmission isolation across two applicants (A's Feb HCBS + Apr-May acute hospital
    # carries INSTITUTIONAL into July with pathway=INSTITUTIONAL_MEDICALLY_NEEDY and stays
    # discharged -> False, even when B has a Mar-Jun INSTITUTIONAL span -> True).
    sim_5 = Simulation(
        situation={
            "people": {
                "discharged_a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-02": "HCBS",
                        "month:2026-04:2": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-04:2": True},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
                "readmit_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-03:4": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["discharged_a"]},
                "m2": {"members": ["readmit_b"]},
            },
            "households": {
                "h1": {"members": ["discharged_a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["readmit_b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert (
        sim_5.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert not bool(sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_5

    # 6. Nested monthly alias consuming annual declarative aggregate preserves float64 precision.
    class _NestedAnnualAggPrecisionR31(Reform):
        def apply(self):
            class r31_ann_agg(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R31 annual aggregate"
                adds = ["interest_income"]

            class r31_mo_agg(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R31 monthly alias of annual aggregate"
                adds = ["r31_ann_agg"]

            if "r31_ann_agg" not in self.variables:
                self.add_variable(r31_ann_agg)
            if "r31_mo_agg" not in self.variables:
                self.add_variable(r31_mo_agg)

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r31_mo_agg"]

            self.update_variable(ssi_unearned_income)

    sim_6 = Simulation(
        reform=_NestedAnnualAggPrecisionR31,
        situation={
            "people": {
                "pa_prec": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 100_000.01},
                    "tax_exempt_interest_income": {YEAR: 100_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["pa_prec"]}},
            "households": {"h": {"members": ["pa_prec"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_6.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_6

    # 7. Signed -$20 dividend offset preserved when ONLY July dividend report is $0 (no July interest report).
    class _SignedDivOffsetOneReportR31(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "interest_income"]
                subtracts = ["dividend_income"]

            self.update_variable(ssi_unearned_income)

    sim_7 = Simulation(
        reform=_SignedDivOffsetOneReportR31,
        situation={
            "people": {
                "pa_signed1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 360.0},
                    "dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["pa_signed1"]}},
            "households": {
                "h": {"members": ["pa_signed1"], "state_code": {YEAR: "PA"}}
            },
        },
    )
    # Gross = 3000 + 30 - 20 = 3010; signed exclusion = 30 - 20 = 10 -> net unearned = 3000;
    # 3000 - 20 - 2554.99 = 425.01 * 6 = 2550.06 > 2550 -> False.
    assert not bool(sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round32_regressions():
    """Verify all 11 Batch 8 Round-32 behavioral fixes (#1-#11)."""
    from policyengine_core.periods import MONTH, YEAR as PE_YEAR
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P2 #1: Expired child (end="2025-12-31") inside monthly alias does not raise TypeError.
    class _ExpiredChildAliasR32(Reform):
        def apply(self):
            class r32_expired_child(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 expired child"
                end = "2025-12-31"
                default_value = 0

            class r32_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 monthly alias"
                adds = ["r32_expired_child"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "r32_mo_alias"]

            if "r32_expired_child" not in self.variables:
                self.add_variable(r32_expired_child)
            if "r32_mo_alias" not in self.variables:
                self.add_variable(r32_mo_alias)
            self.update_variable(ssi_unearned_income)

    sim_1 = Simulation(
        reform=_ExpiredChildAliasR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1

    # P2 #2: Delegating QIT unearned reform preserves active SSI annual-source tracking.
    class _DelegateQitAndAlimonyOnlyR32(Reform):
        def apply(self):
            orig = self.variables[
                "medicaid_ltss_qit_adjusted_unearned_income"
            ].get_formula(PERIOD)

            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return orig(person, period, parameters)

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income"]

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)
            self.update_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_DelegateQitAndAlimonyOnlyR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2

    # P2 #3: Monthly STOCK alias inside annual SSI unearned uses final month ($36,060 not $36,720).
    class _MonthlyStockAliasR32(Reform):
        def apply(self):
            class r32_ann_stock(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "R32 annual stock"
                quantity_type = QuantityType.STOCK
                default_value = 0

            class r32_mo_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 monthly stock"
                quantity_type = QuantityType.STOCK
                adds = ["r32_ann_stock"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "r32_mo_stock"]

            if "r32_ann_stock" not in self.variables:
                self.add_variable(r32_ann_stock)
            if "r32_mo_stock" not in self.variables:
                self.add_variable(r32_mo_stock)
            self.update_variable(ssi_unearned_income)

    sim_3 = Simulation(
        reform=_MonthlyStockAliasR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "r32_ann_stock": {YEAR: 60.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3

    # P2 #4: Negative combined investment alias offset (-$120) preserved in signed cap.
    class _NegCombinedAliasR32(Reform):
        def apply(self):
            class r32_comb_inv(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                label = "R32 combined investment alias"
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "interest_income", "dividend_income"]
                subtracts = ["r32_comb_inv"]

            if "r32_comb_inv" not in self.variables:
                self.add_variable(r32_comb_inv)
            self.update_variable(ssi_unearned_income)

    sim_4 = Simulation(
        reform=_NegCombinedAliasR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 360.0},
                    "dividend_income": {YEAR: 240.0},
                    "r32_comb_inv": {YEAR: 120.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 30.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 20.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4

    # P2 #5: Midyear dated formula on monthly alias ($720 pension Jan-Jun only -> $36,360).
    class _MidyearAliasFormulaR32(Reform):
        def apply(self):
            class r32_midyr_mo_base(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "R32 midyear monthly alias"

                def formula_2026_07_01(person, period, parameters):
                    return np.zeros(person.count, dtype=np.float32)

            r32_midyr_mo_base.__name__ = "r32_midyr_mo"

            class r32_midyr_mo(Variable):
                adds = ["pension_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                adds = ["alimony_income", "r32_midyr_mo"]

            if "r32_midyr_mo" not in self.variables:
                self.add_variable(r32_midyr_mo_base)
            self.update_variable(r32_midyr_mo)
            self.update_variable(ssi_unearned_income)

    sim_5 = Simulation(
        reform=_MidyearAliasFormulaR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "pension_income": {YEAR: 720.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_585.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_5

    # P2 #7: Multi-month hospital span honored by current-month pathway gate (-> UNMODELED / False).
    sim_7 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        sim_7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_7

    # P2 #8: Dense post-build set_input updates PA hospital explicit provenance for both rows.
    sim_8 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    sim_8.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    assert list(
        sim_8.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]
    del sim_8

    # P2 #9: Abolishing medicaid_ltss_is_hospital_inpatient suppresses stored hospital span.
    class _AbolishHospitalR32(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            abol = self.parameters.gov.abolitions
            if "medicaid_ltss_is_hospital_inpatient" not in abol.children:
                abol.add_child(
                    "medicaid_ltss_is_hospital_inpatient",
                    Parameter(
                        "medicaid_ltss_is_hospital_inpatient",
                        data={"values": {"2026-01-01": True}},
                    ),
                )
            else:
                abol.medicaid_ltss_is_hospital_inpatient.update(
                    start="2026-01-01", value=True
                )

    sim_9 = Simulation(
        reform=_AbolishHospitalR32,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_9.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_9

    # P2 #10: WY annual-source QIT deposit preserves float64 cent residual ($297,018.01 -> $2,981.99 -> True).
    sim_10 = Simulation(
        situation={
            "people": {
                "wy": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 3_600_000.0},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 297_018.01
                    },
                }
            },
            "marital_units": {"m": {"members": ["wy"]}},
            "households": {"h": {"members": ["wy"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert float(
        sim_10.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_981.99, abs=0.005)
    assert bool(sim_10.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_10

    # P2 #11: VA va_medicaid_ltss_locality_group carries forward per-person in mixed batch.
    sim_11 = Simulation(
        situation={
            "people": {
                "va_a": {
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
                    "va_medicaid_ltss_locality_group": {"2026-07": "GROUP_III"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_000.0},
                },
                "va_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "va_medicaid_ltss_locality_group": {"2026-08": "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["va_a"]},
                "m2": {"members": ["va_b"]},
            },
            "households": {
                "h1": {"members": ["va_a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["va_b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert (
        sim_11.calculate("va_medicaid_ltss_locality_group", "2026-08").decode_to_str()[
            0
        ]
        == "GROUP_III"
    )
    assert bool(sim_11.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del sim_11


def test_batch8_round33_regressions():
    """Verify all 9 code-level Batch 8 Round-33 P2 fixes."""
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.model_api import MONTH, USD, YEAR as PE_YEAR, Person

    # P2 #1: Monthly STOCK alias over an annual STOCK investment source keeps full $600 exclusion.
    class _R33MonthlyStockAnnualStock(Reform):
        def apply(self):
            class r33_ann_stock_int(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = USD
                label = "Annual stock interest R33"
                quantity_type = QuantityType.STOCK
                adds = ["taxable_interest_income"]

            class r33_mo_stock_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Monthly stock alias R33"
                quantity_type = QuantityType.STOCK
                adds = ["r33_ann_stock_int"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r33_mo_stock_alias"]

            if "r33_ann_stock_int" not in self.variables:
                self.add_variable(r33_ann_stock_int)
            if "r33_mo_stock_alias" not in self.variables:
                self.add_variable(r33_mo_stock_alias)
            self.update_variable(ssi_unearned_income)

    sim_1 = Simulation(
        reform=_R33MonthlyStockAnnualStock,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 600.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_1

    # P2 #2a: Ended declarative monthly alias with no formula keeps float64 gross/exclusion parity at exact $2,550.
    class _R33EndedDeclAlias(Reform):
        def apply(self):
            class r33_ended_mo_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Ended declarative monthly alias R33"
                end = "2026-06-30"
                adds = ["ordinary_dividend_income"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r33_ended_mo_alias"]

            if "r33_ended_mo_alias" not in self.variables:
                self.add_variable(r33_ended_mo_alias)
            self.update_variable(ssi_unearned_income)

    sim_2 = Simulation(
        reform=_R33EndedDeclAlias,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "ordinary_dividend_income": {YEAR: 1_200_000.63},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2

    # P2 #2b: Genuine July-only abolition (with 0000-01-01: False) skips July in both gross AND exclusion collector.
    class _R34JulyAbolishedAlias(Reform):
        def apply(self):
            class r34_jul_ab_alias(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "July-abolished monthly alias R34"
                adds = ["ordinary_dividend_income"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r34_jul_ab_alias"]

            if "r34_jul_ab_alias" not in self.variables:
                self.add_variable(r34_jul_ab_alias)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r34_jul_ab_alias" not in self.parameters.gov.abolitions.children:
                ab_p = Parameter(
                    "gov.abolitions.r34_jul_ab_alias",
                    data={
                        "values": {
                            "0000-01-01": False,
                            "2026-07-01": True,
                            "2026-08-01": False,
                        }
                    },
                )
                self.parameters.gov.abolitions.add_child("r34_jul_ab_alias", ab_p)

    sim_2b = Simulation(
        reform=_R34JulyAbolishedAlias,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    # Genuine July-only abolition: gross = $36,000 + 11/12 * $1,440 = $37,320 ($3,110/mo),
                    # excluded = 11/12 * $1,440 = $1,320 ($110/mo) -> net $3,000/mo - $20 - $2,545 = $435/mo ($2,610 > $2,550 FAIL).
                    # If collector erroneously excluded all 12/12 ($120/mo), balance would drop by $60 to $2,550 PASS.
                    "alimony_income": {YEAR: 36_000.0},
                    "ordinary_dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_545.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert float(sim_2b.calculate("ssi_unearned_income", YEAR)[0]) == pytest.approx(
        37_320.0, abs=0.01
    )
    assert not bool(sim_2b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_2b

    # P2 #2c (R35 P2 #1 & #2): Nested July-abolished monthly alias wrapping annual flow summing monthly dividend alias
    # excludes full 11/12 of $3,600 ($3,300 -> $2,550 PASS), AND neutralized nested monthly source keeps nonzero default ($10/mo -> $2,610 FAIL).
    class _R35NestedAliasAndDefault(Reform):
        def apply(self):
            from policyengine_core.periods import YEAR as YEAR_UNIT

            class r35_inner_mo_div(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Inner monthly dividend alias R35"
                adds = ["ordinary_dividend_income"]

            class r35_mid_ann_flow(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "Middle annual flow summing inner monthly dividend R35"
                adds = ["r35_inner_mo_div"]

            class r35_outer_jul_ab_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Outer July-abolished monthly alias wrapping annual flow R35"
                adds = ["r35_mid_ann_flow"]

            class r35_neut_default_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                default_value = 10.0
                label = "Neutralized monthly source with $10 default R35"

            class r35_neut_passthrough_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Monthly passthrough for neutralized default R36"
                adds = ["r35_neut_default_mo"]

            class ssi_unearned_income(Variable):
                adds = [
                    "alimony_income",
                    "r35_outer_jul_ab_mo",
                    "r35_neut_passthrough_mo",
                ]

            for cls in (
                r35_inner_mo_div,
                r35_mid_ann_flow,
                r35_outer_jul_ab_mo,
                r35_neut_default_mo,
                r35_neut_passthrough_mo,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(ssi_unearned_income)
            self.neutralize_variable("r35_neut_default_mo")
            from policyengine_core.parameters import Parameter

            if "r35_outer_jul_ab_mo" not in self.parameters.gov.abolitions.children:
                ab_p = Parameter(
                    "gov.abolitions.r35_outer_jul_ab_mo",
                    data={
                        "values": {
                            "0000-01-01": False,
                            "2026-07-01": True,
                            "2026-08-01": False,
                        }
                    },
                )
                self.parameters.gov.abolitions.add_child("r35_outer_jul_ab_mo", ab_p)

    sim_2c = Simulation(
        reform=_R35NestedAliasAndDefault,
        situation={
            "people": {
                "p_pass": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    # Alimony $36,000 + $120 neutralized default ($10/mo) + 11/12 * $3,600 ($3,300) = $39,420 gross;
                    # $3,300 excluded -> net $36,120/12 = $3,010/mo; $3,010 - $20 - $2,565 = $425/mo ($2,550 <= $2,550 PASS).
                    "alimony_income": {YEAR: 36_000.0},
                    "r35_inner_mo_div": {
                        f"2026-{m:02d}": (2_500.0 if m == 7 else 100.0)
                        for m in range(1, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_565.0},
                },
                "p_def_fail": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    # Same with $2,555 care: $3,010 - $20 - $2,555 = $435/mo ($2,610 > $2,550 FAIL; dropping $10 default would wrongly pass at $2,550).
                    "alimony_income": {YEAR: 36_000.0},
                    "r35_inner_mo_div": {
                        f"2026-{m:02d}": (2_500.0 if m == 7 else 100.0)
                        for m in range(1, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_pass"]},
                "m2": {"members": ["p_def_fail"]},
            },
            "households": {
                "h1": {"members": ["p_pass"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["p_def_fail"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    assert list(
        sim_2c.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_2c

    # P2 #5: Tuple-valued explicit July hospital axis overrides A's June-July True span on the 0 cell.
    sim_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {PERIOD: False},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
            "axes": (
                (
                    {
                        "name": "medicaid_ltss_is_hospital_inpatient",
                        "period": PERIOD,
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "index": 0,
                    },
                ),
            ),
        },
    )
    pw_5 = sim_5.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    assert pw_5[0] == "SPECIAL_INCOME"
    assert pw_5[2] == "UNMODELED"
    del sim_5

    # P2 #6: Fork isolation, child Holder.delete_arrays provenance restoration, and real dump/restore.
    import tempfile
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )

    sim_6 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {
                        "month:2026-06:2": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    br_6 = sim_6.get_branch("child")
    br_6_del = sim_6.get_branch("child_del")
    sim_6.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    assert list(
        sim_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        br_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    # Nested parent + grandchild override then delete grandchild, then delete parent on grandchild holder:
    # must restore root [True (span), False (explicit override of span)] -> ["UNMODELED", "SPECIAL_INCOME"].
    br_6_del.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    br_6_grand = br_6_del.get_branch("grandchild_del")
    br_6_grand.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    assert list(
        br_6_grand.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    br_6_grand.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="grandchild_del"
    )
    assert list(
        br_6_grand.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    br_6_grand.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="child_del"
    )
    assert list(
        br_6_grand.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    # br_6_del has its own cloned holder and stays isolated until deleted on br_6_del itself.
    assert list(
        br_6_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    br_6_del.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="child_del"
    )
    assert list(
        br_6_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    with tempfile.TemporaryDirectory() as td_6:
        br_6_del.drop_computed_arrays()
        dump_simulation(br_6_del, td_6)
        rest_6 = restore_simulation(td_6, br_6_del.tax_benefit_system)
        assert list(
            rest_6.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME"]
        del rest_6
    del br_6_grand, br_6_del, br_6, sim_6

    # P2 #7: Expired hospital flag (end="2026-06-30") returns False even with True June-July span.
    class _R33ExpiredHosp(Reform):
        def apply(self):
            class medicaid_ltss_is_hospital_inpatient(Variable):
                end = "2026-06-30"

            self.update_variable(medicaid_ltss_is_hospital_inpatient)

    sim_7 = Simulation(
        reform=_R33ExpiredHosp,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        sim_7.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_7.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_7

    # P2 #9: Deleting VA locality carry source resets carried row to default GROUP_I without TypeError.
    sim_9 = Simulation(
        situation={
            "people": {
                "va_a": {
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
                    "va_medicaid_ltss_locality_group": {"2026-07": "GROUP_III"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_600.0,
                        "2026-08": 3_600.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                },
                "va_b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "va_medicaid_ltss_locality_group": {"2026-08": "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_600.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["va_a"]},
                "m2": {"members": ["va_b"]},
            },
            "households": {
                "h1": {"members": ["va_a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["va_b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert (
        sim_9.calculate("va_medicaid_ltss_locality_group", "2026-08").decode_to_str()[0]
        == "GROUP_III"
    )
    sim_9.delete_arrays("va_medicaid_ltss_locality_group", "2026-07")
    assert (
        sim_9.calculate("va_medicaid_ltss_locality_group", "2026-08").decode_to_str()[0]
        == "GROUP_I"
    )
    del sim_9
    gc.collect()

    # R36 P1 #1: PA spenddown on standard singular person/household input (no NameError on h_obj).
    sim_r36_sing = Simulation(
        situation={
            "person": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
            },
            "household": {"state_code": {YEAR: "PA"}},
        },
    )
    assert bool(sim_r36_sing.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_sing

    # R36 P2 #1: January-only abolition on inner monthly dividend flow still excludes Feb-Dec ($1,320).
    class _R36JanAbolishDiv(Reform):
        def apply(self):
            class r36_inner_jan_ab_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Inner monthly flow abolished only in Jan"
                adds = ["dividend_income"]

            class r36_outer_active_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Outer active monthly flow"
                adds = ["r36_inner_jan_ab_mo"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r36_outer_active_mo"]

            for cls in (r36_inner_jan_ab_mo, r36_outer_active_mo):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r36_inner_jan_ab_mo" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r36_inner_jan_ab_mo",
                    Parameter(
                        "gov.abolitions.r36_inner_jan_ab_mo",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2026-02-01": False,
                            }
                        },
                    ),
                )

    sim_r36_p2_1 = Simulation(
        reform=_R36JanAbolishDiv,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r36_p2_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_p2_1

    # R36 P2 #2: Monthly flow consuming monthly stock alias excludes all 11 non-abolished months ($1,100).
    class _R36MonthlyFlowOverStock(Reform):
        def apply(self):
            from policyengine_core.variables import QuantityType

            class r36_inner_mo_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Inner monthly stock dividend alias"
                adds = ["dividend_income"]

            class r36_outer_jul_ab_flow(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Outer monthly flow abolished in July"
                adds = ["r36_inner_mo_stock"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r36_outer_jul_ab_flow"]

            for cls in (r36_inner_mo_stock, r36_outer_jul_ab_flow):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r36_outer_jul_ab_flow" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r36_outer_jul_ab_flow",
                    Parameter(
                        "gov.abolitions.r36_outer_jul_ab_flow",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-07-01": True,
                                "2026-08-01": False,
                            }
                        },
                    ),
                )

    sim_r36_p2_2 = Simulation(
        reform=_R36MonthlyFlowOverStock,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "r36_inner_mo_stock": {
                        f"2026-{m:02d}": (2_500.0 if m == 7 else 100.0)
                        for m in range(1, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r36_p2_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_p2_2

    # R36 P2 #4: Deleting parent hospital override through grandchild of read-only branch
    # reconciles HOSP_EXPLICIT_BIT on grandchild -> ["UNMODELED", "SPECIAL_INCOME"].
    sim_r36_ro = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 2_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {
                        "month:2026-06:2": True,
                        PERIOD: False,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    p_ro = sim_r36_ro.get_branch("parent")
    p_ro.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    p_ro.make_read_only()
    gc_ro = p_ro.get_branch("grandchild")
    gc_ro.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [2_000.0, 2_000.0]
    )
    gc_ro.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        PERIOD, branch_name="parent"
    )
    assert list(
        gc_ro.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    del gc_ro, p_ro, sim_r36_ro

    # R36 P2 #5: Direct SimulationBuilder.build_from_dict preserves default_period for scalar settings.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as _pe_us_sys

    sb_r36 = SimulationBuilder()
    sb_r36.set_default_period("2026-06")
    sim_r36_sb = sb_r36.build_from_dict(
        _pe_us_sys,
        {
            "people": {
                "pa_inwin_readm_pass": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-05": "HCBS",
                        "month:2026-06:2": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {PERIOD: 1},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 2_600.0,
                        PERIOD: 2_600.0,
                    },
                },
                "pa_inwin_peer": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": "HCBS",
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pa_inwin_readm_pass"]},
                "m2": {"members": ["pa_inwin_peer"]},
            },
            "households": {
                "h1": {
                    "members": ["pa_inwin_readm_pass", "pa_inwin_peer"],
                    "state_code": {YEAR: "PA"},
                }
            },
        },
    )
    assert bool(sim_r36_sb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_sb

    # Only January is off. February through December contribute 11 × ($1,440 / 12)
    # in dividends, all excluded. 6 × ($3,000 - $20 - $2,500) = $2,880 > $2,550.
    class _R38DirectJanAb(Reform):
        def apply(self):
            class r38_jan_ab_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Monthly flow abolished in Jan consumed directly by annual ssi_unearned_income"
                adds = ["dividend_income"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r38_jan_ab_mo"]

            if "r38_jan_ab_mo" not in self.variables:
                self.add_variable(r38_jan_ab_mo)
            self.update_variable(ssi_unearned_income)
            from policyengine_core.parameters import Parameter

            if "r38_jan_ab_mo" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r38_jan_ab_mo",
                    Parameter(
                        "gov.abolitions.r38_jan_ab_mo",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2026-02-01": False,
                            }
                        },
                    ),
                )

    sim_r38_1 = Simulation(
        reform=_R38DirectJanAb,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert sim_r38_1.calculate("r38_jan_ab_mo", YEAR)[0] == 1_320
    assert sim_r38_1.calculate("ssi_unearned_income", YEAR)[0] == 36_000 + 1_320
    assert not bool(sim_r38_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Excluding the dividends leaves 6 × ($3,000 - $20 - $2,555) = $2,550,
    # exactly Pennsylvania's inclusive limit.
    sim_r38_1.set_input("medicaid_ltss_cost_of_care", PERIOD, [2_555.0])
    assert bool(sim_r38_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # Counting all $1,320 / 12 = $110 per month raises the balance to $3,210.
    sim_r38_1.set_input(
        "medicaid_ltss_countable_interest_and_dividend_income", PERIOD, [110.0]
    )
    assert not bool(sim_r38_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r38_1
    gc.collect()

    # R38 P2 #2: Deleting hospital override on read-only-forked target and with two
    # unregistered descendants reconciles ancestors before descendants -> [True, False].
    sim_r38_2 = Simulation(
        situation={
            "people": {
                "pa_hosp": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "pa_nf": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pa_hosp"]},
                "m2": {"members": ["pa_nf"]},
            },
            "households": {
                "h1": {"members": ["pa_hosp"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["pa_nf"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    sim_r38_2.make_read_only()
    mid_r38 = sim_r38_2.get_branch("mid_r38")
    mid_r38.set_input("medicaid_ltss_is_hospital_inpatient", PERIOD, [False, False])
    mid_r38.make_read_only()
    leaf_r38 = mid_r38.get_branch("leaf_r38")
    leaf_r38.set_input("medicaid_ltss_is_hospital_inpatient", "2026-08", [False, False])
    mid_r38_h = leaf_r38.get_holder("medicaid_ltss_is_hospital_inpatient")
    mid_r38_h.delete_arrays(PERIOD, branch_name="mid_r38")
    assert list(
        leaf_r38.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]
    del leaf_r38, mid_r38, mid_r38_h, sim_r38_2

    # R38 P2 #4 + R39 P2 #3/#4/#5/#6:
    # (1) PA dump/restore preserves single-month UNKNOWN AND multi-month UNKNOWN
    #     span inside broader INSTITUTIONAL span, plus legacy HOSP_EXPLICIT_BIT + HCBS;
    # (2) Branch delete_arrays on exact June UNKNOWN restores inherited Jun-Jul span;
    # (3) Abolished medicaid_ltss_setting returns UNKNOWN despite covering span;
    # (4) Nested annual alias inside monthly wrapper retains February through December.
    import tempfile

    sim_r38_4 = Simulation(
        situation={
            "people": {
                "pa_unk": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-05": "HCBS",
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {PERIOD: 1},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 2_600.0,
                        PERIOD: 2_600.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["pa_unk"]}},
            "households": {"h": {"members": ["pa_unk"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(sim_r38_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    with tempfile.TemporaryDirectory() as _td_r38:
        dump_simulation(sim_r38_4, _td_r38)
        sim_r38_4_rest = restore_simulation(_td_r38, sim_r38_4.tax_benefit_system)
        assert not bool(
            sim_r38_4_rest.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )
        del sim_r38_4_rest
    del sim_r38_4

    # R39 P2 #3: Branch setting delete_arrays clears _ltss_set_inputs & SETTING_EXPLICIT_BIT
    sim_r39_del = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        PERIOD: 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 2_600.0,
                        PERIOD: 2_600.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    br_r39 = sim_r39_del.get_branch("r39_del_setting")
    br_r39.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN"])
    assert (
        br_r39.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    br_r39.delete_arrays("medicaid_ltss_setting", "2026-06")
    assert (
        br_r39.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    del br_r39, sim_r39_del

    # R39 P2 #4: Dump/restore multi-month UNKNOWN span & legacy HOSP_EXPLICIT_BIT + HCBS
    sim_r39_span = Simulation(
        situation={
            "people": {
                "p_unk_span": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "month:2026-05:4": "INSTITUTIONAL",
                        "month:2026-06:2": "UNKNOWN",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p_leg_hcbs": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "month:2026-05:4": "INSTITUTIONAL",
                        "2026-06": "HCBS",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_unk_span"]},
                "m2": {"members": ["p_leg_hcbs"]},
            },
            "households": {
                "h1": {"members": ["p_unk_span"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["p_leg_hcbs"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    from policyengine_core import periods
    from policyengine_us.tools.ltss_mn_inputs import (
        CARRY_SYNTH_BITMASK_VAR,
        HOSP_EXPLICIT_BIT,
        ltss_setting_at,
    )

    # Simulate legacy snapshot where 2026-06 bitmask only had HOSP_EXPLICIT_BIT (no SETTING_EXPLICIT_BIT)
    sim_r39_span.set_input(CARRY_SYNTH_BITMASK_VAR, "2026-06", [0, HOSP_EXPLICIT_BIT])
    with tempfile.TemporaryDirectory() as _td_r39:
        dump_simulation(sim_r39_span, _td_r39)
        sim_r39_rest = restore_simulation(_td_r39, sim_r39_span.tax_benefit_system)
        rest_s = ltss_setting_at(
            sim_r39_rest.populations["person"], periods.period("2026-06")
        ).decode_to_str()
        assert list(rest_s) == ["UNKNOWN", "HCBS"]
        del sim_r39_rest
    del sim_r39_span

    # R39 P2 #5: Abolished medicaid_ltss_setting returns UNKNOWN even with covering span
    class _R39AbolishSetting(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "medicaid_ltss_setting" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_setting",
                    Parameter(
                        "gov.abolitions.medicaid_ltss_setting",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-07-01": True,
                            }
                        },
                    ),
                )

    sim_r39_ab_s = Simulation(
        reform=_R39AbolishSetting,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        ltss_setting_at(
            sim_r39_ab_s.populations["person"], periods.period(PERIOD)
        ).decode_to_str()[0]
        == "UNKNOWN"
    )
    del sim_r39_ab_s

    # The annual proxy passes 11 × $120 to the outer monthly wrapper ($110/month).
    class _R39NestedJanAb(Reform):
        def apply(self):
            from policyengine_core.periods import YEAR as PE_YEAR
            from policyengine_core.parameters import Parameter

            class r39_jan_ab_inner_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Monthly alias abolished in Jan"
                adds = ["dividend_income"]

            class r39_ann_proxy(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = "currency-USD"
                label = "Annual proxy wrapping Jan-abolished monthly alias"
                adds = ["r39_jan_ab_inner_mo"]

            class r39_outer_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Monthly wrapper around annual proxy"
                adds = ["r39_ann_proxy"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r39_outer_mo"]

            for vc in (r39_jan_ab_inner_mo, r39_ann_proxy, r39_outer_mo):
                if vc.__name__ not in self.variables:
                    self.add_variable(vc)
            self.update_variable(ssi_unearned_income)
            if "r39_jan_ab_inner_mo" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "r39_jan_ab_inner_mo",
                    Parameter(
                        "gov.abolitions.r39_jan_ab_inner_mo",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2026-02-01": False,
                            }
                        },
                    ),
                )

    sim_r39_nest = Simulation(
        reform=_R39NestedJanAb,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    for name in ("r39_jan_ab_inner_mo", "r39_ann_proxy", "r39_outer_mo"):
        assert sim_r39_nest.calculate(name, YEAR)[0] == 1_320
    assert sim_r39_nest.calculate("ssi_unearned_income", YEAR)[0] == 36_000 + 1_320
    # 6 * ($3,000 - $20 - $2,555) = 6 * $425 = $2,550 exact <= $2,550 PASS
    assert bool(sim_r39_nest.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r39_nest


def test_batch8_round40_regressions():
    from policyengine_core import periods
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import MONTH, USD, Person
    from policyengine_us.tools.ltss_mn_inputs import ltss_setting_at

    # R40 P2 #3, #5, #6: Leaf delete on ancestor branch_name="mid", clone isolation, and latest-start span precedence
    sim_r40_span = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-02:2": "INSTITUTIONAL",
                        "month:2026-03:2": "UNKNOWN",
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert (
        ltss_setting_at(
            sim_r40_span.populations["person"], periods.period("2026-03")
        ).decode_to_str()[0]
        == "UNKNOWN"
    )
    sim_r40_cl = sim_r40_span.clone()
    sim_r40_cl.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "HCBS"])
    assert (
        ltss_setting_at(
            sim_r40_span.populations["person"], periods.period("2026-06")
        ).decode_to_str()[1]
        == "INSTITUTIONAL"
    )

    # R40 P2 #7: Ended declarative monthly alias inside nested annual wrapper still contributes $1,440 -> $37,440 -> FAIL
    class _R40EndedDeclAlias(Reform):
        def apply(self):
            from policyengine_core.periods import YEAR as PE_YEAR

            class r40_ended_mo(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Ended declarative monthly alias"
                end = "2025-12-31"
                adds = ["pension_income"]

            class r40_ann_w(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                unit = "currency-USD"
                label = "Annual wrapper"
                adds = ["r40_ended_mo"]

            class r40_outer_m(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Outer monthly wrapper"
                adds = ["r40_ann_w"]

            class ssi_unearned_income(Variable):
                adds = ["alimony_income", "r40_outer_m"]

            for vc in (r40_ended_mo, r40_ann_w, r40_outer_m):
                if vc.__name__ not in self.variables:
                    self.add_variable(vc)
            self.update_variable(ssi_unearned_income)

    sim_r40_end = Simulation(
        reform=_R40EndedDeclAlias,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "alimony_income": {YEAR: 36_000.0},
                    "pension_income": {YEAR: 1_440.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert float(
        sim_r40_end.calculate("ssi_unearned_income", YEAR)[0]
    ) == pytest.approx(37_440.0, abs=0.01)
    assert not bool(
        sim_r40_end.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R42 P2 #3 (Python API / axes / SimulationBuilder / post-build set_input):
    # PA per-person ABD input provenance across unrelated axis expansion,
    # direct SimulationBuilder default-period scalar False, and later set_input.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as _pe_us_sys

    sim_r42_ax = Simulation(
        situation={
            "people": {
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p1": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {"2025": False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 0,
                        "max": 100,
                        "count": 2,
                        "period": YEAR,
                    }
                ]
            ],
        }
    )
    assert [
        bool(x)
        for x in sim_r42_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [False, True, False, True]
    sb_r42 = SimulationBuilder()
    sb_r42.set_default_period(YEAR)
    sim_r42_db = sb_r42.build_from_entities(
        _pe_us_sys,
        {
            "people": {
                "p": {
                    "birth_year": 1960,
                    "is_ssi_aged_blind_disabled": False,
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": "PA"}},
        },
    )
    assert not bool(sim_r42_db.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_r42_si = Simulation(
        situation={
            "people": {
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p1": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {"2025": False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    sim_r42_si.set_input("is_ssi_aged_blind_disabled", YEAR, [False, False])
    assert [
        bool(x)
        for x in sim_r42_si.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ] == [False, False]

    # R41/R42 P2 #4 (Python API branch dump/restore):
    # (a) Parent edits June setting after fork; child deletes its June override ->
    #     must preserve child's pre-fork [UNKNOWN, INSTITUTIONAL] snapshot on live & restore.
    # (b) Writing ancestor-tagged setting directly through child's holder after hospital input ->
    #     must round-trip [UNKNOWN, UNKNOWN] on dump/restore.
    import tempfile
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )

    sim_r41_br = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                    },
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    child_r41 = sim_r41_br.get_branch("child_r41")
    child_r41.set_input("medicaid_ltss_setting", "2026-06", ["HCBS", "HCBS"])
    child_r41.set_input("medicaid_ltss_is_hospital_inpatient", "2026-06", [True, False])
    sim_r41_br.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "UNKNOWN"])
    child_r41.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="child_r41"
    )
    assert list(
        ltss_setting_at(
            child_r41.populations["person"], periods.period("2026-06")
        ).decode_to_str()
    ) == ["UNKNOWN", "INSTITUTIONAL"]
    with tempfile.TemporaryDirectory() as td_r41:
        dump_simulation(child_r41, td_r41)
        rest_r41 = restore_simulation(td_r41, sim_r41_br.tax_benefit_system)
        assert list(
            ltss_setting_at(
                rest_r41.populations["person"], periods.period("2026-06")
            ).decode_to_str()
        ) == ["UNKNOWN", "INSTITUTIONAL"]
    sim_r42_br2 = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    child_r42_b = sim_r42_br2.get_branch("child_r42_b")
    child_r42_b.set_input(
        "medicaid_ltss_is_hospital_inpatient", "2026-06", [True, False]
    )
    child_r42_b.get_holder("medicaid_ltss_setting").set_input(
        "2026-06", ["UNKNOWN", "UNKNOWN"], branch_name="default"
    )
    with tempfile.TemporaryDirectory() as td_r42:
        dump_simulation(child_r42_b, td_r42)
        rest_r42 = restore_simulation(td_r42, sim_r42_br2.tax_benefit_system)
        assert list(
            ltss_setting_at(
                rest_r42.populations["person"], periods.period("2026-06")
            ).decode_to_str()
        ) == ["UNKNOWN", "UNKNOWN"]

    # R42 P2 #7: Colliding axis IDs `p` and `p0` must preserve per-row ABD explicitness
    sim_r43_col = Simulation(
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p"]},
                "m1": {"members": ["p0"]},
            },
            "households": {
                "h0": {"members": ["p"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p0"], "state_code": {YEAR: "PA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "min": 1_800,
                        "max": 2_000,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r43_col.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True, False, True]

    # R42 P2 #8: Dump/restore preserves mixed-year ABD provenance (`[False, True]` live & restored)
    # and delete_arrays on `is_ssi_aged_blind_disabled` cleans up the explicit marker.
    sim_r43_abd_dr = Simulation(
        situation={
            "people": {
                "p26": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p25": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {"2025": False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p26"]},
                "m1": {"members": ["p25"]},
            },
            "households": {
                "h0": {"members": ["p26"], "state_code": {"2025": "PA", YEAR: "PA"}},
                "h1": {"members": ["p25"], "state_code": {"2025": "PA", YEAR: "PA"}},
            },
        }
    )
    assert list(
        sim_r43_abd_dr.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [False, True]
    with tempfile.TemporaryDirectory() as td_r43_abd:
        dump_simulation(sim_r43_abd_dr, td_r43_abd)
        rest_r43_abd = restore_simulation(td_r43_abd, sim_r43_abd_dr.tax_benefit_system)
        assert list(
            rest_r43_abd.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
                bool
            )
        ) == [False, True]
    sim_r43_abd_dr.get_holder("is_ssi_aged_blind_disabled").delete_arrays(YEAR)
    assert list(
        sim_r43_abd_dr.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]

    # R42 P2 #9: Nested grandchild branch (`root -> mid -> leaf`) preserves leaf's
    # pre-fork `default` snapshot after `mid` is edited and `leaf`'s override is deleted.
    sim_r43_nest = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                    },
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    mid_r43 = sim_r43_nest.get_branch("mid_r43")
    leaf_r43 = mid_r43.get_branch("leaf_r43")
    leaf_r43.set_input("medicaid_ltss_setting", "2026-06", ["HCBS", "HCBS"])
    leaf_r43.set_input("medicaid_ltss_is_hospital_inpatient", "2026-06", [True, False])
    mid_r43.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "UNKNOWN"])
    leaf_r43.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="leaf_r43"
    )
    assert list(
        ltss_setting_at(
            leaf_r43.populations["person"], periods.period("2026-06")
        ).decode_to_str()
    ) == ["UNKNOWN", "INSTITUTIONAL"]
    with tempfile.TemporaryDirectory() as td_r43_nest:
        dump_simulation(leaf_r43, td_r43_nest)
        rest_r43_nest = restore_simulation(td_r43_nest, sim_r43_nest.tax_benefit_system)
        assert list(
            ltss_setting_at(
                rest_r43_nest.populations["person"], periods.period("2026-06")
            ).decode_to_str()
        ) == ["UNKNOWN", "INSTITUTIONAL"]

    # R42 P2 #1b: Formula-only `medicaid_ltss_setting` still triggers PA prior-budget replay.
    from policyengine_core.enums import Enum as PeEnum
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
        MedicaidLTSSSetting,
    )

    class _PaFormulaInstSetting(Reform):
        def apply(self):
            class medicaid_ltss_setting(Variable):
                value_type = PeEnum
                possible_values = MedicaidLTSSSetting
                default_value = MedicaidLTSSSetting.UNKNOWN
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        MedicaidLTSSSetting.INSTITUTIONAL.index,
                        dtype=np.int16,
                    )

            self.update_variable(medicaid_ltss_setting)

    sim_r43_fset = Simulation(
        reform=_PaFormulaInstSetting,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_180.0,
                        "2026-08": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {
                        "2026-04": 400.0,
                        "2026-05": 400.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r43_fset.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r43_fset.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )

    # R43 P2 #5: Formula-only pre-budget $400 May health insurance premium reduces
    # July balance to $2,360 <= $2,550 -> PASS even with no direct expense inputs.
    class _PaFormulaPremR44(Reform):
        def apply(self):
            class pa_medicaid_ltss_mno_health_insurance_premiums(Variable):
                def formula(person, period, parameters):
                    val = 400.0 if str(period) == "2026-05" else 0.0
                    return np.full(person.count, val, dtype=np.float32)

            self.update_variable(pa_medicaid_ltss_mno_health_insurance_premiums)

    sim_r44_fprem = Simulation(
        reform=_PaFormulaPremR44,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 2_520.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r44_fprem.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )

    # R43 P2 #12: Neutralized is_ssi_aged_blind_disabled input must not suppress
    # birth_year=1960 PA SPECIAL_INCOME eligibility.
    class _NeutAbdR44(Reform):
        def apply(self):
            self.neutralize_variable("is_ssi_aged_blind_disabled")

    sim_r44_neut = Simulation(
        reform=_NeutAbdR44,
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert (
        sim_r44_neut.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # R43 P2 #13: One-cell axis (count=1) with colliding p/p0 IDs and unavailable
    # marker still resolves per-row ABD accurately ([False, True]).
    class _NeutAbdMkR44(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_abd_explicit_marker")

    sim_r44_ax1 = Simulation(
        reform=_NeutAbdMkR44,
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1960},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "p0": {
                    "birth_year": {YEAR: 1960},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "p_u65_exp_abd": {
                    # R44 P2 #7: explicit ABD=True on under-65 row with birth_year=1976
                    # and birth_month=6 must remain SPECIAL_INCOME even when
                    # medicaid_ltss_abd_explicit_marker is neutralized.
                    "birth_year": {YEAR: 1976},
                    "social_security_birth_month": {YEAR: 6},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m0": {"members": ["p"]},
                "m1": {"members": ["p0"]},
                "m2": {"members": ["p_u65_exp_abd"]},
            },
            "households": {
                "h0": {"members": ["p"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["p_u65_exp_abd"], "state_code": {YEAR: "PA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "min": 2_000,
                        "max": 2_000,
                        "count": 1,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r44_ax1.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True, True]
    assert list(
        sim_r44_ax1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R44 P2 #4: Formula-backed March $400 premium allowed by a June-filed
    # July budget (ao=1 at July) must be discovered during August replay so
    # July qualifies and consumes June's $400 covered bill -> August fails.
    class _PaFormulaMarPremR45(Reform):
        def apply(self):
            from policyengine_us.model_api import Variable

            class pa_medicaid_ltss_mno_health_insurance_premiums(Variable):
                def formula(person, period, parameters):
                    if str(period) == "2026-03":
                        return np.full(person.count, 400.0, dtype=np.float32)
                    return np.zeros(person.count, dtype=np.float32)

            self.update_variable(pa_medicaid_ltss_mno_health_insurance_premiums)

    sim_r45_mar_prem = Simulation(
        reform=_PaFormulaMarPremR45,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-07": 1,
                        "2026-08": 0,
                    },
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_446.67,
                        "2026-08": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 400.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r45_mar_prem.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r45_mar_prem.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )

    # R43 P2 #14: Deleting ancestor tag `mid` through `leaf`'s private setting holder
    # restores `["UNKNOWN", "INSTITUTIONAL"]` via ltss_setting_at (and pathway
    # `["UNMODELED", "SPECIAL_INCOME"]`) both live and after dump/restore while
    # leaving `mid`'s untouched holder at `["UNKNOWN", "UNKNOWN"]`.
    from policyengine_core import periods as _pe_p_r44
    from policyengine_us.tools.ltss_mn_inputs import ltss_setting_at as _ltss_set_r44

    sim_r44_leaf_del = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "UNKNOWN",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    mid_r44 = sim_r44_leaf_del.get_branch("mid_r44")
    mid_r44.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "UNKNOWN"])
    leaf_r44 = mid_r44.get_branch("leaf_r44")
    leaf_r44.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="mid_r44"
    )
    _p6_r44 = _pe_p_r44.period("2026-06")
    assert list(
        _ltss_set_r44(leaf_r44.populations["person"], _p6_r44).decode_to_str()
    ) == ["UNKNOWN", "INSTITUTIONAL"]
    assert list(
        _ltss_set_r44(mid_r44.populations["person"], _p6_r44).decode_to_str()
    ) == ["UNKNOWN", "UNKNOWN"]
    with tempfile.TemporaryDirectory() as td_r44_leaf:
        dump_simulation(leaf_r44, td_r44_leaf)
        rest_r44_leaf = restore_simulation(td_r44_leaf, leaf_r44.tax_benefit_system)
        assert list(
            _ltss_set_r44(rest_r44_leaf.populations["person"], _p6_r44).decode_to_str()
        ) == ["UNKNOWN", "INSTITUTIONAL"]
        assert list(
            rest_r44_leaf.calculate(
                "medicaid_ltss_financial_pathway", "2026-06"
            ).decode_to_str()
        ) == ["UNMODELED", "SPECIAL_INCOME"]
    assert list(
        leaf_r44.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME"]

    # R44 P2 #8: Deleting `mid`'s June-July setting span through `leaf`'s holder
    # must NOT wipe `mid`'s untouched exact June hospital override `[False, False]`.
    from policyengine_us.tools.ltss_mn_inputs import (
        ltss_is_hospital_inpatient_at as _ltss_hosp_r45,
    )

    sim_r45_span_hosp = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"month:2026-06:2": "INSTITUTIONAL"},
                    "medicaid_ltss_is_hospital_inpatient": {"month:2026-06:2": True},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    mid_r45 = sim_r45_span_hosp.get_branch("mid_r45")
    mid_r45.set_input(
        "medicaid_ltss_setting", "month:2026-06:2", ["INSTITUTIONAL", "INSTITUTIONAL"]
    )
    mid_r45.set_input("medicaid_ltss_is_hospital_inpatient", "2026-06", [False, False])
    leaf_r45 = mid_r45.get_branch("leaf_r45")
    leaf_r45.get_holder("medicaid_ltss_setting").delete_arrays(
        "month:2026-06:2", branch_name="mid_r45"
    )
    assert list(
        _ltss_hosp_r45(
            leaf_r45.populations["person"],
            _p6_r44,
            leaf_r45.tax_benefit_system.parameters,
        ).astype(bool)
    ) == [False, False]
    with tempfile.TemporaryDirectory() as td_r45_h:
        dump_simulation(leaf_r45, td_r45_h)
        rest_r45_h = restore_simulation(td_r45_h, leaf_r45.tax_benefit_system)
        assert list(
            _ltss_hosp_r45(
                rest_r45_h.populations["person"],
                _p6_r44,
                rest_r45_h.tax_benefit_system.parameters,
            ).astype(bool)
        ) == [False, False]
        assert list(
            rest_r45_h.calculate(
                "medicaid_ltss_financial_pathway", "2026-06"
            ).decode_to_str()
        ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        leaf_r45.calculate("medicaid_ltss_financial_pathway", "2026-06").decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R44 P2 #9: Deleting default-tagged June hospital and setting inputs through
    # child's private holders must keep child's own explicit `["UNKNOWN", "HCBS"]`
    # June setting both live AND after dump/restore.
    sim_r45_ch_unk = Simulation(
        situation={
            "people": {
                "p0": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {
                        "month:2026-06:2": "INSTITUTIONAL",
                        "2026-06": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": False},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "PA"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    ch_r45 = sim_r45_ch_unk.get_branch("ch_r45")
    ch_r45.set_input("medicaid_ltss_setting", "2026-06", ["UNKNOWN", "HCBS"])
    ch_r45.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        "2026-06", branch_name="default"
    )
    ch_r45.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="default"
    )
    assert list(
        _ltss_set_r44(ch_r45.populations["person"], _p6_r44).decode_to_str()
    ) == ["UNKNOWN", "HCBS"]
    with tempfile.TemporaryDirectory() as td_r45_u:
        dump_simulation(ch_r45, td_r45_u)
        rest_r45_u = restore_simulation(td_r45_u, ch_r45.tax_benefit_system)
        assert list(
            _ltss_set_r44(rest_r45_u.populations["person"], _p6_r44).decode_to_str()
        ) == ["UNKNOWN", "HCBS"]

    # Round-46/47 P2 #3: Dated March-only premium formula reusing the EXACT
    # baseline formula from April (at $3,180 July balance with $2,200 July care,
    # requiring BOTH March $400 premium & June $400 bill -> Jul True, Aug False).
    class _PaDatedMarOnlyPremR46(Reform):
        def apply(self):
            _base_prem_fn = self.variables[
                "pa_medicaid_ltss_mno_health_insurance_premiums"
            ].get_formula("2026-01")

            class pa_medicaid_ltss_mno_health_insurance_premiums(Variable):
                def formula_2026_03_01(person, period, parameters):
                    return person.empty_array() + 400.0

                formula_2026_04_01 = _base_prem_fn

            self.update_variable(pa_medicaid_ltss_mno_health_insurance_premiums)

    sim_r46_dated_prem = Simulation(
        reform=_PaDatedMarOnlyPremR46,
        situation={
            "people": {
                "p": {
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
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-07": 1,
                        "2026-08": 0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_200.0,
                        "2026-08": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 400.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r46_dated_prem.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    assert not bool(
        sim_r46_dated_prem.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )

    # Round-46/47 P2 #6: Deleting June setting or hospital flag on mutable parent
    # must NOT fail with ReadOnlySimulationError when a child branch is read-only
    # (including when the child owns a local setting/bitmask).
    sim_r46_ro_par = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    ch_r46_ro = sim_r46_ro_par.get_branch("ch_r46_ro")
    ch_r46_ro.set_input("medicaid_ltss_setting", "2026-06", ["INSTITUTIONAL"])
    ch_r46_ro.make_read_only()
    sim_r46_ro_par.get_holder("medicaid_ltss_setting").delete_arrays(
        "2026-06", branch_name="default"
    )
    sim_r46_ro_par.get_holder("medicaid_ltss_is_hospital_inpatient").delete_arrays(
        "2026-06", branch_name="default"
    )
    assert list(
        _ltss_set_r44(ch_r46_ro.populations["person"], _p6_r44).decode_to_str()
    ) == ["INSTITUTIONAL"]

    # Round-48 regressions (all 4 runtime P2s from Round 47):
    # P2 #1: PA dated August 1 medicaid_ltss_setting formula blocks October reuse of July $400 bill.
    class _DatedAugSettingR48(Reform):
        def apply(self):
            class medicaid_ltss_setting(Variable):
                def formula_2026_08_01(person, period, parameters):
                    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
                        MedicaidLTSSSetting,
                    )

                    return np.full(
                        person.count, MedicaidLTSSSetting.INSTITUTIONAL.index
                    )

            self.update_variable(medicaid_ltss_setting)

    sim_r48_pa = Simulation(
        reform=_DatedAugSettingR48,
        situation={
            "people": {
                "pa1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-10": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 2_500.0,
                        "2026-08": 2_500.0,
                        "2026-10": 2_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                }
            },
            "marital_units": {"m0": {"members": ["pa1"]}},
            "households": {"h0": {"members": ["pa1"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r48_pa.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    assert not bool(
        sim_r48_pa.calculate("is_medicaid_ltss_income_eligible", "2026-10")[0]
    )

    # Round-50 P2 #1: Consistent dated-formula expense handling between August
    # budget calculation and October replay (direct July $400 bill + dated Jan
    # 2027 $440 formula -> August qualifies at $2,460 -> True, consuming July's
    # $400 bill so October fails at $2,880 > $2,550 -> False).
    class _PaDatedJanBillR50(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "PA dated Jan 2027 medical expense R50"

                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, 440.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_r50_pa = Simulation(
        reform=_PaDatedJanBillR50,
        situation={
            "people": {
                "p": {
                    "age": {"2026": 75, "2027": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                        "2026-10": 3_500.0,
                        "2027-01": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_000.0,
                        "2026-10": 3_000.0,
                        "2026-11": 3_000.0,
                        "2026-12": 3_000.0,
                        "2027-01": 2_580.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {"members": ["p"], "state_code": {"2026": "PA", "2027": "PA"}}
            },
        },
    )
    assert bool(sim_r50_pa.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    assert not bool(
        sim_r50_pa.calculate("is_medicaid_ltss_income_eligible", "2026-10")[0]
    )
    del sim_r50_pa
    # Release earlier Round 40-48 simulations before constructing Round 51-52 reform cases.
    del (
        sim_r48_pa,
        sim_r46_dated_prem,
        sim_r46_ro_par,
        ch_r46_ro,
        sim_r40_span,
        sim_r40_cl,
        sim_r40_end,
        sim_r42_ax,
        sim_r42_db,
        sim_r42_si,
        sim_r41_br,
        child_r41,
        rest_r41,
        sim_r42_br2,
        child_r42_b,
        rest_r42,
        sim_r43_col,
        sim_r43_abd_dr,
        rest_r43_abd,
        sim_r43_nest,
        mid_r43,
        leaf_r43,
        rest_r43_nest,
        sim_r43_fset,
        sim_r44_fprem,
        sim_r44_neut,
        sim_r44_ax1,
        sim_r45_mar_prem,
        sim_r44_leaf_del,
        mid_r44,
        leaf_r44,
        rest_r44_leaf,
        sim_r45_span_hosp,
        mid_r45,
        leaf_r45,
        rest_r45_h,
        sim_r45_ch_unk,
        ch_r45,
        rest_r45_u,
    )
    system.simulation = None

    # Round-51 P2 #1: Unrelated household's January $40 bill must not override
    # first applicant's dated Jan $440 formula (both $2,580 and $2,520 Jan care).
    sim_r51_pa1 = Simulation(
        reform=_PaDatedJanBillR50,
        situation={
            "people": {
                "p_2580": {
                    "age": {"2026": 75, "2027": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                        "2026-10": 3_500.0,
                        "2027-01": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_000.0,
                        "2026-10": 3_000.0,
                        "2026-11": 3_000.0,
                        "2026-12": 3_000.0,
                        "2027-01": 2_580.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                },
                "p_2520": {
                    "age": {"2026": 75, "2027": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True, "2027": True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2027-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-10": "NONE",
                        "2027-01": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-10": 1,
                        "2027-01": 1,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2026-07": 5_000.0,
                        "2026-08": 2_000.0,
                        "2026-10": 2_000.0,
                    },
                    "pa_medicaid_ltss_mno_application_month_offset": {
                        "2026-08": 0,
                        "2026-10": 0,
                    },
                    "pa_medicaid_ltss_mno_budget_start_offset": {
                        "2026-08": 0,
                        "2026-10": 3,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                        "2026-10": 3_500.0,
                        "2027-01": 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-07": 3_000.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_000.0,
                        "2026-10": 3_000.0,
                        "2026-11": 3_000.0,
                        "2026-12": 3_000.0,
                        "2027-01": 2_520.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 400.0},
                },
                "p_other": {
                    "age": {"2026": 75, "2027": 75},
                    "medicaid_ltss_medically_needy_expenses": {"2027-01": 40.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_2580"]},
                "m2": {"members": ["p_2520"]},
                "m3": {"members": ["p_other"]},
            },
            "households": {
                "h1": {
                    "members": ["p_2580"],
                    "state_code": {"2026": "PA", "2027": "PA"},
                },
                "h2": {
                    "members": ["p_2520"],
                    "state_code": {"2026": "PA", "2027": "PA"},
                },
                "h3": {
                    "members": ["p_other"],
                    "state_code": {"2026": "PA", "2027": "PA"},
                },
            },
        },
    )
    assert list(
        sim_r51_pa1.calculate("is_medicaid_ltss_income_eligible", "2026-08")[:2]
    ) == [
        True,
        True,
    ]
    assert list(
        sim_r51_pa1.calculate("is_medicaid_ltss_income_eligible", "2026-10")[:2]
    ) == [
        False,
        False,
    ]
    del sim_r51_pa1
    # (Static PA filing-order Sep/Oct/Mar replay cases moved to is_medicaid_ltss_income_eligible.yaml.)

    # Round-51/52 P2: VA student-cap lookback honors dated receives_ssi formulas
    # even alongside another applicant's Jan False, isolates annual receives_ssi=True,
    # and respects January receives_ssi simulation axes.
    class _VaDatedSsiR51(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Dated VA receives_ssi R51"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, period.start.month in (1, 2, 3, 4, 5), dtype=bool
                    )

            self.update_variable(receives_ssi)

    sim_r51_va3 = Simulation(
        reform=_VaDatedSsiR51,
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "receives_ssi": {"2026-01": False},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert not bool(
        sim_r51_va3.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    del sim_r51_va3

    sim_r52_va_ax = Simulation(
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "receives_ssi": {"2026": True, "2026-07": False},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "receives_ssi": {"2026-01": False},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "receives_ssi",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-01",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r52_va_ax.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False, False, False]
    del sim_r52_va_ax

    sim_r51_va4 = Simulation(
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "receives_ssi": {"2026": True, "2026-07": False},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "receives_ssi": {"2026-01": False},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert not bool(
        sim_r51_va4.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    del sim_r51_va4

    # Round-51 P2 #5: VA June direct $10 prior unpaid bill must not suppress
    # July $100 dated formula bill ($480 -> $380 <= $421.94 -> True).
    class _VaDatedPriorBillR51(Reform):
        def apply(self):
            class va_medicaid_ltss_prior_period_unpaid_medical_bills(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Dated VA prior unpaid bills R51"

                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            self.update_variable(va_medicaid_ltss_prior_period_unpaid_medical_bills)

    sim_r51_va5 = Simulation(
        reform=_VaDatedPriorBillR51,
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        "2026-07": 2_500.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0
                    },
                    "va_medicaid_ltss_prior_period_unpaid_medical_bills": {
                        "2026-06": 10.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {"2026": "VA"}}},
        },
    )
    assert bool(sim_r51_va5.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    del sim_r51_va5

    # Round-52 P2 #4: PA/VA expense formula helper honors defined_for gate.
    class _VaDefinedForBillR52(Reform):
        def apply(self):
            class va_medicaid_ltss_prior_period_unpaid_medical_bills(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_disabled"
                label = "Gated VA prior unpaid bills R52"

                def formula_2026_07_01(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            self.update_variable(va_medicaid_ltss_prior_period_unpaid_medical_bills)

    sim_r52_va_df = Simulation(
        reform=_VaDefinedForBillR52,
        situation={
            "people": {
                "p1": {
                    "age": {"2026": 70},
                    "is_disabled": {"2026": False},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        "2026-07": 2_500.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_000.0
                    },
                },
                "p2": {
                    "age": {"2026": 70},
                    "va_medicaid_ltss_prior_period_unpaid_medical_bills": {
                        "2026-07": 10.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert not bool(
        sim_r52_va_df.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    del sim_r52_va_df

    # Round-52 P2 #5 & #6: WY axis tiling (np.tile) and post-build set_input False.
    sit_wy_r52 = {
        "people": {
            "cont": {
                "birth_year": {"2026": 2005},
                "social_security_birth_month": {"2026": 7},
                "social_security_birth_day": {"2026": 15},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "wy_medicaid_ltss_is_state_hospital_inpatient": {
                    "2026-06": True,
                    "2026-07": True,
                },
            },
            "readm": {
                "birth_year": {"2026": 2005},
                "social_security_birth_month": {"2026": 7},
                "social_security_birth_day": {"2026": 15},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "medicaid_ltss_setting": {
                    "2026-06": "INSTITUTIONAL",
                    "2026-07": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "wy_medicaid_ltss_is_state_hospital_inpatient": {
                    "2026-06": True,
                    "2026-07": True,
                },
                "wy_medicaid_ltss_imd_has_pre_age_21_service_days": {"2026-07": False},
            },
        },
        "marital_units": {"m1": {"members": ["cont"]}, "m2": {"members": ["readm"]}},
        "households": {
            "h1": {"members": ["cont"], "state_code": {"2026": "WY"}},
            "h2": {"members": ["readm"], "state_code": {"2026": "WY"}},
        },
    }
    sim_wy_pb = Simulation(situation=sit_wy_r52)
    assert list(
        sim_wy_pb.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED"]
    sim_wy_pb.set_input(
        "wy_medicaid_ltss_imd_has_pre_age_21_service_days", "2026-07", [False, False]
    )
    assert list(
        sim_wy_pb.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    del sim_wy_pb

    sim_wy_ax = Simulation(
        situation={
            **sit_wy_r52,
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "count": 2,
                        "min": 1_000,
                        "max": 2_000,
                        "period": "2026-07",
                        "target": "cont",
                    }
                ]
            ],
        }
    )
    assert list(
        sim_wy_ax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_wy_ax

    # Round-53 P2 #1 declarative PA replay case moved to is_medicaid_ltss_income_eligible.yaml per R53 P2 #6.

    # Round-53 P2 #2: VA receives_ssi axis with index=1 preserves p1's annual SSI input.
    sim_va_r53 = Simulation(
        situation={
            "people": {
                "p1": {
                    "birth_year": {"2026": 2004},
                    "social_security_birth_month": {"2026": 7},
                    "social_security_birth_day": {"2026": 15},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "is_full_time_student": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "receives_ssi": {"2026": True, "2026-07": False},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 100.0,
                        "2026-07": 3_000.0,
                    },
                },
                "p2": {"age": {"2026": 70}, "receives_ssi": {"2026-01": False}},
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "receives_ssi",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-01",
                        "index": 1,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_va_r53.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(bool)
    ) == [False, False, False, False]
    del sim_va_r53

    # Round-53 P2 #3: Active July expense formula with string end="2026-07-31" does not raise TypeError.
    class _VaEndStrExpR53(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                end = "2026-07-31"
                label = "VA ended MN expenses R53"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_end_r53 = Simulation(
        reform=_VaEndStrExpR53,
        situation={
            "people": {
                "p_form": {
                    "age": {"2026": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_345.0
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 1_000.0
                    },
                },
                "p_dir": {
                    "age": {"2026": 75},
                    "is_ssi_aged_blind_disabled": {"2026": True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_345.0
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 0.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_form"]},
                "m2": {"members": ["p_dir"]},
            },
            "households": {
                "h1": {"members": ["p_form"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["p_dir"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert list(
        sim_end_r53.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False]
    del sim_end_r53

    # Round-53 P2 #4 & #5: WY branch/clone False provenance isolation, canonical period key, and direct flag axis.
    sim_wy_r53_p = Simulation(
        situation={
            "people": {
                k: {
                    kk: vv
                    for kk, vv in v.items()
                    if kk != "wy_medicaid_ltss_imd_has_pre_age_21_service_days"
                }
                for k, v in sit_wy_r52["people"].items()
            },
            "marital_units": sit_wy_r52["marital_units"],
            "households": sit_wy_r52["households"],
        }
    )
    sim_wy_r53_p.set_input(
        "wy_medicaid_ltss_imd_has_pre_age_21_service_days", "2026-07", [False, False]
    )
    br_wy_r53 = sim_wy_r53_p.get_branch("child_wy_r53")
    cl_wy_r53 = sim_wy_r53_p.clone(clone_tax_benefit_system=False)
    assert list(
        br_wy_r53.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    assert list(
        cl_wy_r53.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    cl_wy_r53.get_holder(
        "wy_medicaid_ltss_imd_has_pre_age_21_service_days"
    ).delete_arrays("2026-07")
    assert list(
        sim_wy_r53_p.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    del br_wy_r53, cl_wy_r53, sim_wy_r53_p

    sim_wy_r53_dax = Simulation(
        situation={
            "people": {
                "cont": sit_wy_r52["people"]["cont"],
                "readm": {
                    **sit_wy_r52["people"]["readm"],
                    "wy_medicaid_ltss_imd_has_pre_age_21_service_days": {
                        "month:2026-07": False
                    },
                },
            },
            "marital_units": sit_wy_r52["marital_units"],
            "households": sit_wy_r52["households"],
            "axes": [
                [
                    {
                        "name": "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-07",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_wy_r53_dax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == [
        "UNMODELED",
        "UNMODELED",
        "SPECIAL_INCOME",
        "UNMODELED",
    ]
    del sim_wy_r53_dax

    # Round-54 P2 #1-#4: PA mixed reformed+direct June pre-budget bill, VA
    # receives_ssi axis with period alias month:2026-01:1 & all-False reform,
    # and WY tuple axis ((axis,),).
    class _PaJuneRefR54(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                end = "2026-06-30"

                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        440.0 if str(period) == "2026-06" else 0.0,
                        dtype=np.float32,
                    )

            self.update_variable(medicaid_ltss_medically_needy_expenses)

    _pa_r54_m = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    _pa_r54_p = {
        "age": {"2026": 75},
        "is_ssi_aged_blind_disabled": {"2026": True},
        "medicaid_ltss_setting": {m: "INSTITUTIONAL" for m in _pa_r54_m},
        "medicaid_ltss_waiver": {m: "NONE" for m in _pa_r54_m},
        "medicaid_ltss_non_delaware_assistance_unit_size": {m: 1 for m in _pa_r54_m},
        "medicaid_ltss_countable_resources": {"2026-07": 2_000},
        "medicaid_ltss_reported_gross_unearned_income": {m: 3_500 for m in _pa_r54_m},
        "medicaid_ltss_cost_of_care": {m: 3_000 for m in _pa_r54_m},
        "pa_medicaid_ltss_mno_application_month_offset": {"2026-07": 0},
    }
    sim_pa_r54 = Simulation(
        reform=_PaJuneRefR54,
        situation={
            "people": {
                "ref_only": dict(_pa_r54_p),
                "dir_june": {
                    **_pa_r54_p,
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 440.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ref_only"]},
                "m2": {"members": ["dir_june"]},
            },
            "households": {
                "h1": {"members": ["ref_only"], "state_code": {"2026": "PA"}},
                "h2": {"members": ["dir_june"], "state_code": {"2026": "PA"}},
            },
        },
    )
    assert list(
        sim_pa_r54.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(bool)
    ) == [True, True]
    del sim_pa_r54

    _va_r54_sit = {
        "people": {
            "p1": {
                "birth_year": {"2026": 2004},
                "social_security_birth_month": {"2026": 7},
                "social_security_birth_day": {"2026": 15},
                "is_ssi_aged_blind_disabled": {"2026": True},
                "is_full_time_student": {"2026": True},
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "receives_ssi": {
                    "2026-02": True,
                    "2026-03": True,
                    "2026-04": True,
                    "2026-05": True,
                    "2026-07": False,
                },
                "medicaid_ltss_reported_gross_earned_income": {
                    "2026-01": 2_410.0,
                    "2026-02": 2_410.0,
                    "2026-03": 2_410.0,
                    "2026-04": 2_410.0,
                    "2026-05": 100.0,
                    "2026-07": 3_000.0,
                },
            },
            "p2": {"age": {"2026": 70}},
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": {"2026": "VA"}},
            "h2": {"members": ["p2"], "state_code": {"2026": "VA"}},
        },
        "axes": (
            (
                {
                    "name": "receives_ssi",
                    "count": 2,
                    "min": 0,
                    "max": 1,
                    "period": "month:2026-01:1",
                    "index": np.int64(0),
                },
            ),
        ),
    }
    sim_va_r54_al = SimulationBuilder().build_from_entities(system, _va_r54_sit)
    assert list(
        sim_va_r54_al.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False, False, False]
    del sim_va_r54_al

    class _VaSsiFalseRefR54(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(receives_ssi)

    _va_r54_ref_sit = {
        **_va_r54_sit,
        "people": {
            **_va_r54_sit["people"],
            "p2": {"age": {"2026": 70}, "receives_ssi": {"2026-01": False}},
        },
        "axes": [
            [
                {
                    "name": "receives_ssi",
                    "count": 2,
                    "min": 0,
                    "max": 1,
                    "period": "2026-01",
                    "index": 0,
                }
            ]
        ],
    }
    sim_va_r54_rf = Simulation(reform=_VaSsiFalseRefR54, situation=_va_r54_ref_sit)
    assert list(
        sim_va_r54_rf.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, False, False, False]
    del sim_va_r54_rf

    # Round-55 P2 #3 & #4: Post-build set_input("receives_ssi", "2026-01", [True, False])
    # and direct person-input period alias "month:2026-01:1" under all-False reform.
    _va_r55_no_ax = {k: v for k, v in _va_r54_ref_sit.items() if k != "axes"}
    sim_va_r55_si = Simulation(reform=_VaSsiFalseRefR54, situation=_va_r55_no_ax)
    sim_va_r55_si.set_input("receives_ssi", "2026-01", [True, False])
    assert list(
        sim_va_r55_si.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]
    del sim_va_r55_si

    # Round-55 P2 #1 & #2: PA abolished June expense must NOT be restored by formula
    # fallback, and PA negative expense axis index (-4) must preserve explicit $0.
    class _PaJuneAbolRefR55(Reform):
        def apply(self):
            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(
                        person.count,
                        440.0 if str(period) == "2026-06" else 0.0,
                        dtype=np.float32,
                    )

            self.update_variable(medicaid_ltss_medically_needy_expenses)
            from policyengine_core.parameters import Parameter as _PePar55

            abol_e = _PePar55(
                "gov.abolitions.medicaid_ltss_medically_needy_expenses",
                data={"values": {"2026-06-01": True, "2026-07-01": False}},
            )
            if (
                "medicaid_ltss_medically_needy_expenses"
                not in self.parameters.gov.abolitions.children
            ):
                self.parameters.gov.abolitions.add_child(
                    "medicaid_ltss_medically_needy_expenses", abol_e
                )

    _pa_r55_sit = {
        "people": {
            "a": {
                "age": {"2026": 75},
                "is_ssi_aged_blind_disabled": {"2026": True},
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
                "medicaid_ltss_cost_of_care": {"2026-07": 3_000.0},
            },
            "b": {
                "age": {"2026": 75},
                "is_ssi_aged_blind_disabled": {"2026": True},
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
                "medicaid_ltss_cost_of_care": {"2026-07": 3_000.0},
                "medicaid_ltss_medically_needy_expenses": {"2026-06": 440.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {"2026": "PA"}},
            "h2": {"members": ["b"], "state_code": {"2026": "PA"}},
        },
    }
    sim_pa_r55_ab = Simulation(reform=_PaJuneAbolRefR55, situation=_pa_r55_sit)
    assert list(
        sim_pa_r55_ab.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]
    del sim_pa_r55_ab

    _pa_r55_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": -4,
                    "min": 0,
                    "max": 440,
                    "count": 2,
                }
            ]
        ],
    }
    sim_pa_r55_neg = Simulation(reform=_PaJuneRefR54, situation=_pa_r55_ax)
    assert list(
        sim_pa_r55_neg.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, True, True, True]
    del sim_pa_r55_neg

    sim_wy_r54_tup = Simulation(
        situation={
            "people": sit_wy_r52["people"],
            "marital_units": sit_wy_r52["marital_units"],
            "households": sit_wy_r52["households"],
            "axes": (
                (
                    {
                        "name": "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
                        "count": 2,
                        "min": 0,
                        "max": 1,
                        "period": "2026-07",
                        "index": 0,
                    },
                ),
            ),
        }
    )
    assert list(
        sim_wy_r54_tup.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_wy_r54_tup

    # Round-56 regressions (all 4 Round-55 model P2s):
    # (1) VA mixed "2026-01" vs "month:2026-01:1" receives_ssi under monthly all-False reform -> [False, False].
    class _VaRecSsiMonthlyFalseR56(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(receives_ssi)

    def _va_stu_person_r56(ssi_map):
        return {
            "birth_year": {"2026": 2004},
            "social_security_birth_month": {"2026": 7},
            "social_security_birth_day": {"2026": 15},
            "is_ssi_aged_blind_disabled": {"2026": True},
            "is_full_time_student": {"2026": True},
            "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
            "medicaid_ltss_waiver": {"2026-07": "NONE"},
            "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
            "medicaid_ltss_reported_gross_earned_income": {
                "2026-01": 2_410.0,
                "2026-02": 2_410.0,
                "2026-03": 2_410.0,
                "2026-04": 2_410.0,
                "2026-05": 100.0,
                "2026-07": 3_000.0,
            },
            "receives_ssi": {
                "2026-02": True,
                "2026-03": True,
                "2026-04": True,
                "2026-05": True,
                "2026-07": False,
                **ssi_map,
            },
        }

    sim_va_r56_mix = Simulation(
        reform=_VaRecSsiMonthlyFalseR56,
        situation={
            "people": {
                "a": _va_stu_person_r56({"2026-01": True}),
                "b": _va_stu_person_r56({"month:2026-01:1": True}),
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["b"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert list(
        sim_va_r56_mix.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, False]
    del sim_va_r56_mix

    # (2) VA annual 2026: True fallback alongside peer 2026-01: False under monthly reform -> [False, True].
    sim_va_r56_ann = Simulation(
        reform=_VaRecSsiMonthlyFalseR56,
        situation={
            "people": {
                "a": _va_stu_person_r56({"2026": True}),
                "b": _va_stu_person_r56({"2026-01": False}),
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2026": "VA"}},
                "h2": {"members": ["b"], "state_code": {"2026": "VA"}},
            },
        },
    )
    assert list(
        sim_va_r56_ann.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, True]
    del sim_va_r56_ann

    # (3) PA Boolean index=False expense axis preserves explicit $0 under June reform -> [False, True, True, True].
    _pa_r56_bool_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": False,
                    "min": 0,
                    "max": 440,
                    "count": 2,
                }
            ]
        ],
    }
    sim_pa_r56_bool = Simulation(reform=_PaJuneRefR54, situation=_pa_r56_bool_ax)
    assert list(
        sim_pa_r56_bool.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [False, True, True, True]
    del sim_pa_r56_bool

    # (4) PA 1-point multidimensional expense axis (count=1, index=-2, min=max=0) + 2nd axis count=2 constructs cleanly.
    _pa_r56_1pt_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": -2,
                    "min": 0,
                    "max": 0,
                    "count": 1,
                }
            ],
            [
                {
                    "name": "medicaid_ltss_cost_of_care",
                    "period": "2026-07",
                    "index": 0,
                    "min": 3_000,
                    "max": 3_100,
                    "count": 2,
                }
            ],
        ],
    }
    sim_pa_r56_1pt = Simulation(situation=_pa_r56_1pt_ax)
    assert (
        sim_pa_r56_1pt.calculate("is_medicaid_ltss_income_eligible", "2026-07").size
        == 4
    )
    del sim_pa_r56_1pt

    # Batch 8 Round-57 regressions covering both Round-56 code P2s:
    # (1) VA dated abolition of receives_ssi in January returns [True, True] in July
    #     instead of restoring raw January receives_ssi=True inputs.
    class _VaJanSsiAbolAndRefR57(Reform):
        def apply(self):
            class receives_ssi(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            self.update_variable(receives_ssi)
            from policyengine_core.parameters import Parameter

            if "receives_ssi" not in self.parameters.gov.abolitions.children:
                ab_p = Parameter(
                    "gov.abolitions.receives_ssi",
                    data={
                        "values": {
                            "0000-01-01": False,
                            "2026-01-01": True,
                            "2026-02-01": False,
                        }
                    },
                )
                self.parameters.gov.abolitions.add_child("receives_ssi", ab_p)
            else:
                self.parameters.gov.abolitions.receives_ssi.update(
                    period="2026-01", value=True
                )

    _va_r57_abol_sit = {
        "people": {
            "a": {
                "age": {YEAR: 20},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "is_ssi_disabled": {YEAR: True},
                "is_full_time_student": {YEAR: True},
                "receives_ssi": {
                    "2026-01": True,
                    "2026-02": True,
                    "2026-03": True,
                    "2026-04": True,
                    "2026-05": True,
                },
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "medicaid_ltss_reported_gross_earned_income": {
                    "2026-01": 2_410.0,
                    "2026-02": 2_410.0,
                    "2026-03": 2_410.0,
                    "2026-04": 2_410.0,
                    "2026-05": 100.0,
                    "2026-07": 3_000.0,
                },
                "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
            },
            "b": {
                "age": {YEAR: 20},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "is_ssi_disabled": {YEAR: True},
                "is_full_time_student": {YEAR: True},
                "receives_ssi": {
                    "month:2026-01:1": True,
                    "2026-02": True,
                    "2026-03": True,
                    "2026-04": True,
                    "2026-05": True,
                },
                "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-07": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                "medicaid_ltss_reported_gross_earned_income": {
                    "2026-01": 2_410.0,
                    "2026-02": 2_410.0,
                    "2026-03": 2_410.0,
                    "2026-04": 2_410.0,
                    "2026-05": 100.0,
                    "2026-07": 3_000.0,
                },
                "medicaid_ltss_cost_of_care": {"2026-07": 1_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
        },
    }
    sim_va_r57_abol = Simulation(
        reform=_VaJanSsiAbolAndRefR57, situation=_va_r57_abol_sit
    )
    assert list(
        sim_va_r57_abol.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, True]
    del sim_va_r57_abol

    # (2) PA 1-point multidimensional index=-2 expense axis under June expense reform
    #     stamps explicit marker ONLY on row 2 (leaving unswept copy row 0 at reform $440)
    #     -> July [True, True, False, True].
    _pa_r57_1pt_ax = {
        **_pa_r55_sit,
        "axes": [
            [
                {
                    "name": "medicaid_ltss_medically_needy_expenses",
                    "period": "2026-06",
                    "index": -2,
                    "min": 0,
                    "max": 0,
                    "count": 1,
                }
            ],
            [
                {
                    "name": "age",
                    "period": "2026",
                    "index": 0,
                    "min": 75,
                    "max": 76,
                    "count": 2,
                }
            ],
        ],
    }
    sim_pa_r57_1pt = Simulation(reform=_PaJuneRefR54, situation=_pa_r57_1pt_ax)
    assert list(
        sim_pa_r57_1pt.calculate(
            "medicaid_ltss_medically_needy_expenses_explicit_marker", "2026-06"
        ).astype(bool)
    ) == [False, True, True, True]
    assert list(
        sim_pa_r57_1pt.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    ) == [True, True, False, True]
    del sim_pa_r57_1pt
    system.simulation = None
