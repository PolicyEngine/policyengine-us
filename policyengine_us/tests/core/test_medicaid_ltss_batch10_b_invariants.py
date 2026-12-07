"""Invariant and regression tests for Batch 10 (LA, WV, MD) institutional Medicaid LTSS financial screens."""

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
FINANCIAL = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.financial
HOME_EQUITY = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
SSI = system.parameters.gov.ssa.ssi


def test_batch10_round19_regressions():
    """Verify all 3 Batch 10 Round-19 ADD proxy fixes (2 P1 + 1 P2)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import ADD, USD, Person

    YEAR = "2026"

    class _AddEdgeCasesR19(Reform):
        def apply(self):
            class r19_flag(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R19 bool flag"

                def formula(person, period, parameters):
                    return np.full(person.count, True, dtype=bool)

            class r19_step(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R19 monthly step"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, float(period.start.month * 100), dtype=np.float32
                    )

            class r19_const(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R19 const 100"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            if "r19_flag" not in self.variables:
                self.add_variable(r19_flag)
            if "r19_step" not in self.variables:
                self.add_variable(r19_step)
            if "r19_const" not in self.variables:
                self.add_variable(r19_const)

            class medicaid_ltss_cost_of_care(Variable):
                def formula(person, period, parameters):
                    # bool ADD over Jan-Feb -> 2; mid-month start month:2026-01-15:2 -> 100+200 = 300;
                    # integer year 2026 -> 12 * 100 = 1200; single-month mid-month bool ADD
                    # month:2026-01-15:1 -> int64(1) normalized to 2026-01; plain annual read of
                    # monthly flow without options -> 12 * 100 = 1200.
                    # Total = 2*1000 + 300 + 1200 + 1*100 + 1200 = 4800.
                    b_sum = person("r19_flag", "month:2026-01:2", options=[ADD])
                    b_one = person("r19_flag", "month:2026-01-15:1", options=[ADD])
                    assert b_one.dtype != bool
                    mid_sum = person("r19_step", "month:2026-01-15:2", options=[ADD])
                    yr_sum = person("r19_const", 2026, options=[ADD])
                    plain_yr = person("r19_const", 2026)
                    return (
                        b_sum * 1_000.0 + mid_sum + yr_sum + b_one * 100.0 + plain_yr
                    ).astype(np.float32)

            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r19 = Simulation(
        reform=_AddEdgeCasesR19,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_cost_of_care": {"2026-01": 100.0},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 4_800.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 4_800.0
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
    # Row b gets cost_of_care = 2*1000 + 300 + 1200 + 100 + 1200 = 4800 (>= 4800 - 101 PNA = 4699 -> True),
    # whereas plain annual undercount (100) gives 3700 (False).
    assert list(
        sim_r19.calculate("is_medicaid_ltss_income_eligible", "2026-01").astype(bool)
    ) == [False, True]
    from policyengine_core import periods
    from policyengine_us.tools.ltss_mn_inputs import eval_reformed_sparse_var_core

    coc_res = eval_reformed_sparse_var_core(
        sim_r19.populations["person"],
        periods.period("2026-01"),
        sim_r19.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r19.branch_name,
    )
    assert float(coc_res[1]) == pytest.approx(4_800.0, abs=0.01)

    # Round-21 regressions: plain annual read of a monthly STOCK returns the final month ($100, not $1,200),
    # and single-period YEAR/DAY ADD on custom helpers preserves computed rows ([100, 100]).
    from policyengine_core.periods import DAY, YEAR as YEAR_UNIT
    from policyengine_core.variables import QuantityType

    class _R21StockAndSingleAddReform(Reform):
        def apply(self):
            class r21_monthly_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "R21 monthly stock"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class r21_yearly_helper(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R21 yearly helper"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", f"{period.start.year}-01")

            class r21_daily_helper(Variable):
                value_type = float
                entity = Person
                definition_period = DAY
                unit = USD
                label = "R21 daily helper"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", f"{period.start.year}-01")

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R21 MMMNA 100"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R21 cost of care"

                def formula(person, period, parameters):
                    stock_ann = person("r21_monthly_stock", period.this_year)
                    yr_add = person(
                        "r21_yearly_helper", period.this_year, options=[ADD]
                    )
                    day_add = person("r21_daily_helper", "2026-01-01", options=[ADD])
                    return stock_ann + yr_add + day_add

            if "r21_monthly_stock" not in self.variables:
                self.add_variable(r21_monthly_stock)
            if "r21_yearly_helper" not in self.variables:
                self.add_variable(r21_yearly_helper)
            if "r21_daily_helper" not in self.variables:
                self.add_variable(r21_daily_helper)
            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r21 = Simulation(
        reform=_R21StockAndSingleAddReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_mmmna": {"2026-01": 100.0},
                    "medicaid_ltss_cost_of_care": {"2026-01": 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    coc_r21 = eval_reformed_sparse_var_core(
        sim_r21.populations["person"],
        periods.period("2026-01"),
        sim_r21.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r21.branch_name,
    )
    # Row b gets stock_ann (100, NOT 1200) + yr_add (100) + day_add (100) = 300!
    assert float(coc_r21[1]) == pytest.approx(300.0, abs=0.01)

    # R22 P1 #2 & #3: Rolling single-year ADD ("year:2026-07:1") must evaluate the
    # canonical January-start year ($100, not $700), AND plain annual reads of a
    # monthly stock/flow abolished in Jan and restored in Feb must return $0.
    class _R22RollingAndAbolReform(Reform):
        def apply(self):
            class r22_date_sensitive_year(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R22 date-sensitive year helper"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, float(period.start.month * 100), dtype=np.float32
                    )

            class r22_abol_stock(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "R22 abolished-in-Jan monthly stock"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class r22_abol_flow(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.FLOW
                unit = USD
                label = "R22 abolished-in-Jan monthly flow"

                def formula(person, period, parameters):
                    return np.full(person.count, 100.0, dtype=np.float32)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R22 cost of care"

                def formula(person, period, parameters):
                    roll_yr = person(
                        "r22_date_sensitive_year", "year:2026-07:1", options=[ADD]
                    )
                    abol_s = person("r22_abol_stock", "2026")
                    abol_f = person("r22_abol_flow", "2026")
                    return roll_yr + abol_s + abol_f

            if "r22_date_sensitive_year" not in self.variables:
                self.add_variable(r22_date_sensitive_year)
            if "r22_abol_stock" not in self.variables:
                self.add_variable(r22_abol_stock)
            if "r22_abol_flow" not in self.variables:
                self.add_variable(r22_abol_flow)
            self.update_variable(medicaid_ltss_cost_of_care)

            def _add_r22_abol(params):
                from policyengine_core.parameters import Parameter

                for nm in ("r22_abol_stock", "r22_abol_flow"):
                    if nm not in params.gov.abolitions.children:
                        params.gov.abolitions.add_child(
                            nm,
                            Parameter(
                                nm,
                                data={
                                    "values": {
                                        "0000-01-01": False,
                                        "2026-01-01": True,
                                        "2026-02-01": False,
                                    }
                                },
                            ),
                        )
                return params

            self.modify_parameters(_add_r22_abol)

    sim_r22 = Simulation(
        reform=_R22RollingAndAbolReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_cost_of_care": {"2026-01": 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    coc_r22 = eval_reformed_sparse_var_core(
        sim_r22.populations["person"],
        periods.period("2026-01"),
        sim_r22.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r22.branch_name,
    )
    # Row b gets roll_yr (100 from canonical Jan start, NOT 700) + abol_s (0) + abol_f (0) = 100!
    assert float(coc_r22[1]) == pytest.approx(100.0, abs=0.01)


def test_batch10_round24_regressions():
    """Verify all 5 Batch 10 Round-23 P1 fixes:
    1. MD overlapping excluded bank interest is never deducted twice (current + prior 6-month cap usage).
    2. MD medically needy eligibility applies COMAR 10.09.24.07K ABD disregards ($20 general, $65 + IRWE + 1/2 earned, BWE).
    3. Plain rolling-year reads keep their start date ($700) while ADD canonicalizes ($100).
    4. Multi-year and multi-day ADD preserve computed rows in mixed sparse inputs.
    5. Enum-valued reform helpers preserve Core EnumArray encoding and equality comparisons.
    """
    from policyengine_core import periods
    from policyengine_core.enums import Enum
    from policyengine_core.periods import DAY, MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import ADD, USD, Person
    from policyengine_us.tools.ltss_mn_inputs import eval_reformed_sparse_var_core

    YEAR, PERIOD = "2026", "2026-07"

    # P1 #3, #4, #5: Plain rolling-year ($700), multi-year ADD ($200), multi-day ADD ($20), Enum helpers.
    class _R24YN(Enum):
        NO = "No"
        YES = "Yes"

    class _R24ProxyReform(Reform):
        def apply(self):
            class r24_date_yr(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "R24 date-sensitive year helper"

                def formula(person, period, parameters):
                    return np.full(
                        person.count, float(period.start.month * 100), dtype=np.float32
                    )

            class r24_day_helper(Variable):
                value_type = float
                entity = Person
                definition_period = DAY
                unit = USD
                label = "R24 daily helper reading sparse sibling"

                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_mmmna", period.first_month) * 0.0
                    ) + 10.0

            class r24_enum_str(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                label = "R24 enum string helper"

                def formula(person, period, parameters):
                    return "YES"

            class r24_enum_arr(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                label = "R24 enum array helper"

                def formula(person, period, parameters):
                    return _R24YN.encode(np.full(person.count, "YES"))

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R24 cost of care"

                def formula(person, period, parameters):
                    plain_roll = person("r24_date_yr", "year:2026-07:1")  # 700
                    add_roll = person(
                        "r24_date_yr", "year:2026-07:1", options=[ADD]
                    )  # 100
                    multi_yr = person(
                        "r24_date_yr", "year:2026-01:2", options=[ADD]
                    )  # 200
                    multi_day = person(
                        "r24_day_helper", "day:2026-07-01:2", options=[ADD]
                    )  # 20
                    e1 = (person("r24_enum_str", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 5.0
                    e2 = (person("r24_enum_arr", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 3.0
                    return plain_roll + add_roll + multi_yr + multi_day + e1 + e2

            for cls in (r24_date_yr, r24_day_helper, r24_enum_str, r24_enum_arr):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r24 = Simulation(
        reform=_R24ProxyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                    "medicaid_ltss_mmmna": {PERIOD: 3_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    coc_r24 = eval_reformed_sparse_var_core(
        sim_r24.populations["person"],
        periods.period(PERIOD),
        sim_r24.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r24.branch_name,
    )
    assert [float(x) for x in coc_r24] == pytest.approx([50.0, 1_028.0], abs=0.01)

    # R25 P1 #9: Enum defined_for masking happens BEFORE encoding so unenabled None rows
    # mask to default NO instead of raising ValueError.
    class _R25DefForEnumReform(Reform):
        def apply(self):
            class r25_enabled(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R25 enabled"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 80

            class r25_enum_none(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                defined_for = "r25_enabled"
                label = "R25 enum returning None on disabled rows"

                def formula(person, period, parameters):
                    en = person("r25_enabled", period)
                    return np.where(en, _R24YN.YES, None)

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R25 cost of care"

                def formula(person, period, parameters):
                    return (person("r25_enum_none", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 3_000.0

            for cls in (r25_enabled, r25_enum_none):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r25_df = Simulation(
        reform=_R25DefForEnumReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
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
        sim_r25_df.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]

    # R25 P2 #1 & #2: Plain multi-year stock/flow reads ("year:2026-07:2") without ADD
    # AND one-month enum ADD (options=[ADD]) preserve sparse carried values.
    from policyengine_core.variables import QuantityType

    class _R25MultiYearAndEnumAdd(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Input-only stock MMMNA R25"

            class r25_enum_mo(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                label = "R25 monthly enum helper"

                def formula(person, period, parameters):
                    return np.where(
                        person("medicaid_ltss_mmmna", period) > 0,
                        _R24YN.YES,
                        _R24YN.NO,
                    )

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R25 multi-year stock + 1-mo enum ADD"

                def formula(person, period, parameters):
                    st_2yr = person("medicaid_ltss_mmmna", "year:2026-07:2")
                    e_add = (
                        person("r25_enum_mo", period, options=[ADD]) == _R24YN.YES
                    ).astype(np.float32) * 100.0
                    return st_2yr + e_add

            self.replace_variable(medicaid_ltss_mmmna)
            if "r25_enum_mo" not in self.variables:
                self.add_variable(r25_enum_mo)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r25_my = Simulation(
        reform=_R25MultiYearAndEnumAdd,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2028-06": 400.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {PERIOD: 123.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    sim_r25_my.tax_benefit_system.auto_carry_over_input_variables = True
    coc_r25_my = eval_reformed_sparse_var_core(
        sim_r25_my.populations["person"],
        periods.period(PERIOD),
        sim_r25_my.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r25_my.branch_name,
    )
    assert [float(x) for x in coc_r25_my] == pytest.approx([50.0, 223.0], abs=0.01)

    # R26 P1 #3 (MD reform equal to gross does NOT double-subtract $20),
    # P1 #11 (enum defined_for with numeric indices [-99, YES.index] -> [NO, YES]),
    # P2 #2 (plain 2-year start-date abolition -> 0),
    # P2 #3 (unchanged helper & annual flow plain/DIVIDE preserve $123 sparse carry),
    # P2 #4 (numeric reform returning None yields default 432, not NaN).
    class _R26MdCiReform3000(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r26_md_ci = Simulation(
        reform=_R26MdCiReform3000,
        situation={
            "people": {
                "eq_gross": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
                "diff_gross": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["eq_gross"]},
                "m2": {"members": ["diff_gross"]},
            },
            "households": {
                "h1": {"members": ["eq_gross"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["diff_gross"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r26_md_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]

    from policyengine_core.periods import YEAR as PE_YEAR
    from policyengine_us.model_api import DIVIDE

    class _R26ProxySuite(Reform):
        def apply(self):
            class r26_enum_num_idx(Variable):
                value_type = Enum
                possible_values = _R24YN
                default_value = _R24YN.NO
                entity = Person
                definition_period = MONTH
                defined_for = "is_ssi_aged_blind_disabled"
                label = "R26 enum returning numeric indices"

                def formula(person, period, parameters):
                    return np.array([-99, _R24YN.YES.index], dtype=np.int64)

            class r26_none_helper(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 432.0
                label = "R26 helper returning None"

                def formula(person, period, parameters):
                    return None

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Input-only stock MMMNA R26"

            class r26_annual_flow_helper(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                unit = USD
                label = "R26 annual flow helper"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", period) * 12.0

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R26 proxy comprehensive probe"

                def formula(person, period, parameters):
                    e_ok = (person("r26_enum_num_idx", period) == _R24YN.YES).astype(
                        np.float32
                    ) * 100.0
                    n_def = person("r26_none_helper", period)
                    af_plain = person("r26_annual_flow_helper", period)
                    af_div = person("r26_annual_flow_helper", period, options=[DIVIDE])
                    return e_ok + n_def + af_plain + af_div

            self.replace_variable(medicaid_ltss_mmmna)
            for v_cls in (r26_enum_num_idx, r26_none_helper, r26_annual_flow_helper):
                if v_cls.__name__ not in self.variables:
                    self.add_variable(v_cls)
            self.update_variable(medicaid_ltss_cost_of_care)

    sim_r26_px = Simulation(
        reform=_R26ProxySuite,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_mmmna": {"2026-12": 400.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_mmmna": {PERIOD: 123.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    sim_r26_px.tax_benefit_system.auto_carry_over_input_variables = True
    coc_r26_px = eval_reformed_sparse_var_core(
        sim_r26_px.populations["person"],
        periods.period(PERIOD),
        sim_r26_px.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r26_px.branch_name,
    )
    # Row 0 direct 50; Row 1 = 100 (enum YES) + 432 (None default) + 123 (plain) + 123 (DIVIDE) = 778
    assert [float(x) for x in coc_r26_px] == pytest.approx([50.0, 778.0], abs=0.01)

    # P2 #2 + P2 #3 (unchanged helper & 2-year start-date abolition)
    class _R26Abolish2Yr(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                unit = USD
                label = "Input-only stock MMMNA R26 abol"

            class medicaid_ltss_cost_of_care(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "R26 2yr abolition"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_mmmna", "year:2026-07:2")

            self.replace_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_cost_of_care)
            self.modify_parameters(
                lambda p: (
                    p.gov.abolitions.medicaid_ltss_mmmna.update(
                        period="2026-07", value=True
                    )
                    or p
                )
            )

    sim_r26_ab = Simulation(
        reform=_R26Abolish2Yr,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2028-06": 400.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 50.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {PERIOD: 123.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    sim_r26_ab.tax_benefit_system.auto_carry_over_input_variables = True
    coc_r26_ab = eval_reformed_sparse_var_core(
        sim_r26_ab.populations["person"],
        periods.period(PERIOD),
        sim_r26_ab.tax_benefit_system.parameters,
        "medicaid_ltss_cost_of_care",
        branch_name=sim_r26_ab.branch_name,
    )
    assert [float(x) for x in coc_r26_ab] == pytest.approx([50.0, 0.0], abs=0.01)

    # R27 P1 #1, #2, #3, #5, #6, #7 & P2 #1: Targeted regressions for Batch 10 R26 findings.
    # P1 #1: Countable-income reform $3,000 alongside $3,200 gross pension governs LA/WV spenddown & avoids MD double-deduction.
    class _R27Ci3000(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Fixed $3,000 CI R27"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_r27_ci = Simulation(
        reform=_R27Ci3000,
        situation={
            "people": {
                "la_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "la_medicaid_ltss_parish_region": {PERIOD: "URBAN"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                },
                "wv_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                },
                "md_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_850.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["la_p"]},
                "m2": {"members": ["wv_p"]},
                "m3": {"members": ["md_p"]},
            },
            "households": {
                "h1": {"members": ["la_p"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["wv_p"], "state_code": {YEAR: "WV"}},
                "h3": {"members": ["md_p"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r27_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False]

    # P1 #2, #3, #5, #6, #7: Prior June aid does not suppress July MD gift; MD countable bank interest excluded;
    # explicit monthly_age=22 retains July 2 attainment SEIE; LA/WV/MD monthly_age & peer ABD isolation; WV Census no double irregular.
    sim_r27_mix = Simulation(
        situation={
            "people": {
                "md_jun_aid": {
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
                    "medicaid_ltss_state_local_needs_based_assistance": {
                        "2026-06": 100.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        PERIOD: 100.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                },
                "md_bank_cnt": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_100.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 100.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                },
                "la_age64_m65": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "la_age65_m64": {
                    "age": {YEAR: 65},
                    "monthly_age": {PERIOD: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "wv_75_unset_abd": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["md_jun_aid"]},
                "m2": {"members": ["md_bank_cnt"]},
                "m3": {"members": ["la_age64_m65"]},
                "m4": {"members": ["la_age65_m64"]},
                "m5": {"members": ["wv_75_unset_abd"]},
            },
            "households": {
                "h1": {
                    "members": ["md_jun_aid", "md_bank_cnt"],
                    "state_code": {YEAR: "MD"},
                },
                "h2": {
                    "members": ["la_age64_m65", "la_age65_m64"],
                    "state_code": {YEAR: "LA"},
                },
                "h3": {"members": ["wv_75_unset_abd"], "state_code": {YEAR: "WV"}},
            },
        }
    )
    assert list(
        sim_r27_mix.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, True, False, True]
    del sim_r27_ci, sim_r27_mix

    # Round-28/29 P1 #1a, #1b & #2:
    # (a) MD countable-income reform adding non-zero reported dividends ($300)
    #     must NOT be classified as a passthrough ($3,300 - $109 = $3,191 > $2,850 -> FAIL).
    # (b) MD aggregate identity wrapping a reformed individual_countable_income ($3,300)
    #     must NOT be classified as a passthrough ($3,191 > $2,880 -> FAIL).
    # (c) MD countable-income reform adding $0.01 to $3,000 must NOT be swallowed by
    #     default np.allclose rtol ($3,000.01 - $109 = $2,891.01 > $2,891.00 -> FAIL).
    # (d) MD pure countable-income identity reform must STILL apply COMAR .07F(4)
    #     seasonal projection ($72k * 0.5 / 6 + $3k -> $5,838.50 available > $4,000 -> FAIL).
    class _MdAddDivReformR28(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD CI adding reported dividends"

                def formula(person, period, parameters):
                    return person(
                        "medicaid_ltss_individual_countable_income", period
                    ) + np.maximum(
                        person("medicaid_ltss_reported_dividend_income", period), 0.0
                    )

            self.replace_variable(medicaid_ltss_countable_income)

    class _MdWrapIndReformR29(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD reformed individual CI $3,300"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_300.0, dtype=np.float32)

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD aggregate identity wrapping reformed individual CI"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_individual_countable_income)
            self.replace_variable(medicaid_ltss_countable_income)

    _ONE_CENT_R30 = np.float32(0.01)

    class _MdAddOneCentReformR29(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD CI + $0.01 (no numeric co_consts)"

                def formula(person, period, parameters):
                    return (
                        person("medicaid_ltss_individual_countable_income", period)
                        + _ONE_CENT_R30
                    )

            self.replace_variable(medicaid_ltss_countable_income)

    class _MdPureIdentityReformR29(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD pure CI identity passthrough"

                def formula(person, period, parameters):
                    return person("medicaid_ltss_individual_countable_income", period)

            self.replace_variable(medicaid_ltss_countable_income)

    _r29_md_base_sit = {
        "people": {
            "p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                "medicaid_ltss_reported_dividend_income": {PERIOD: 300.0},
                # $2,900 care cleanly distinguishes baseline PASS ($2,571 <= $2,900)
                # from reformed FAIL ($3,300 - $109 = $3,191 > $2,900).
                "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
    }
    sim_r30_md_div_base = Simulation(situation=_r29_md_base_sit)
    assert bool(
        sim_r30_md_div_base.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r28_md_div = Simulation(reform=_MdAddDivReformR28, situation=_r29_md_base_sit)
    assert not bool(
        sim_r28_md_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r29_md_wrap = Simulation(
        reform=_MdWrapIndReformR29,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(
        sim_r29_md_wrap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r29_md_cent = Simulation(
        reform=_MdAddOneCentReformR29,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_891.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(
        sim_r29_md_cent.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    # Round-30 P1 #1: MD pure identity reform on ordinary cent amount ($3,000.11)
    # must match cent-recovered individual income and preserve BOTH seasonal
    # projection (FAIL at $4,000 care) AND ABD disregards (PASS at $2,880 care).
    sim_r29_md_seas = Simulation(
        reform=_MdPureIdentityReformR29,
        situation={
            "people": {
                "p_seas": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income": {
                        YEAR: 72_000.0
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "medicaid_ltss_cost_of_care": {PERIOD: 4_000.0},
                },
                "p_abd": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_seas"]},
                "m2": {"members": ["p_abd"]},
            },
            "households": {
                "h1": {"members": ["p_seas"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_abd"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r29_md_seas.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [False, True]
    del (
        sim_r30_md_div_base,
        sim_r28_md_div,
        sim_r29_md_wrap,
        sim_r29_md_cent,
        sim_r29_md_seas,
    )

    # Round-29/30 P2 #1, #2 & #4:
    # (a) Computed cross-entity household defined_for masks via .members(...),
    #     direct household("person_var", period) aggregation, declarative adds,
    #     and YEAR-scoped Household formula checking period.start.month == 1
    #     all preserve sparse inputs ([42.0, 42.0]).
    # (b) Nested Dec -> unchanged baseline Nov helper -> unchanged baseline Oct
    #     dated parameter-backed adds exercises raw tbs.parameters values_list scan.
    from policyengine_core.parameters import Parameter
    from policyengine_us.model_api import Household
    from policyengine_us.system import system as _base_sys_r30

    class _CrossEntComputedAndNestedAddsR29(Reform):
        def apply(self):
            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Formula-free MMMNA R29"
                default_value = 0

            class hh_flag_computed_r29(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH computed mask from carried MMMNA R29"
                default_value = False

                def formula(household, period, parameters):
                    return household.any(
                        household.members("medicaid_ltss_mmmna", period) > 0
                    )

            class hh_flag_direct_r30(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH direct aggregation mask R30"
                default_value = False

                def formula(household, period, parameters):
                    return household("medicaid_ltss_mmmna", period) > 0

            class hh_adds_r30(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                adds = ["medicaid_ltss_mmmna"]
                label = "HH declarative adds R30"

            class hh_year_jan_mask_r30(Variable):
                value_type = bool
                entity = Household
                definition_period = PE_YEAR
                label = "HH annual mask checking January start R30"
                default_value = False

                def formula(household, period, parameters):
                    return np.full(household.count, period.start.month == 1, dtype=bool)

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_flag_computed_r29"
                label = "Computed cross-entity defined_for CI R29"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            class medicaid_ltss_individual_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_flag_direct_r30"
                label = "Direct HH agg defined_for R30"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_adds_r30"
                label = "Declarative HH adds defined_for R30"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            class medicaid_ltss_gross_earned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "hh_year_jan_mask_r30"
                label = "Annual HH mask defined_for R30"

                def formula(person, period, parameters):
                    return np.full(person.count, 42.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_mmmna)
            for _nv in (
                hh_flag_computed_r29,
                hh_flag_direct_r30,
                hh_adds_r30,
                hh_year_jan_mask_r30,
            ):
                if _nv.__name__ not in self.variables:
                    self.add_variable(_nv)
            self.replace_variable(medicaid_ltss_countable_income)
            self.replace_variable(medicaid_ltss_individual_countable_income)
            self.replace_variable(medicaid_ltss_gross_unearned_income)
            self.replace_variable(medicaid_ltss_gross_earned_income)

    sim_r29_ce = Simulation(
        reform=_CrossEntComputedAndNestedAddsR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-06": 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-07": 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    p_ent_r29 = sim_r29_ce.populations["person"]
    for _v_ce, _p_ce in (
        ("medicaid_ltss_countable_income", PERIOD),
        ("medicaid_ltss_individual_countable_income", PERIOD),
        ("medicaid_ltss_gross_unearned_income", PERIOD),
        ("medicaid_ltss_gross_earned_income", "2026-08"),
    ):
        ce_out = eval_reformed_sparse_var_core(
            p_ent_r29,
            periods.period(_p_ce),
            sim_r29_ce.tax_benefit_system.parameters,
            _v_ce,
            nonnegative=False,
        )
        assert list(ce_out) == pytest.approx([42.0, 42.0], abs=0.01)

    class _NestedDatedAddsR29(Reform):
        def apply(self):
            if "r29_dated_adds" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r29_dated_adds",
                    Parameter(
                        "gov.r29_dated_adds",
                        data={
                            "values": {
                                "2026-10-01": ["medicaid_ltss_mmmna"],
                                "2026-11-01": [],
                            }
                        },
                    ),
                )

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Formula-free MMMNA nested R29"
                default_value = 0

            class oct_dated_adds_r29(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                adds = "gov.r29_dated_adds"
                label = "Oct dated adds R29"

            class nov_helper_r29(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Nov helper reading Oct dated adds R29"

                def formula(person, period, parameters):
                    return person("oct_dated_adds_r29", period.offset(-1, "month"))

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Dec CI reading Nov helper R29"

                def formula(person, period, parameters):
                    return person("nov_helper_r29", period.offset(-1, "month"))

            self.replace_variable(medicaid_ltss_mmmna)
            if "oct_dated_adds_r29" not in self.variables:
                self.add_variable(oct_dated_adds_r29)
            if "nov_helper_r29" not in self.variables:
                self.add_variable(nov_helper_r29)
            self.replace_variable(medicaid_ltss_countable_income)

    sim_r29_nested = Simulation(
        reform=_NestedDatedAddsR29,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-10": 77.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {"2026-09": 42.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    # Register unchanged baseline helpers so _is_reformed_in_tbs returns False
    # on oct_dated_adds_r29 & nov_helper_r29 and exercises raw values_list scan.
    _base_sys_r30.variables["oct_dated_adds_r29"] = (
        sim_r29_nested.tax_benefit_system.variables["oct_dated_adds_r29"]
    )
    _base_sys_r30.variables["nov_helper_r29"] = (
        sim_r29_nested.tax_benefit_system.variables["nov_helper_r29"]
    )
    try:
        nested_out = eval_reformed_sparse_var_core(
            sim_r29_nested.populations["person"],
            periods.period("2026-12"),
            sim_r29_nested.tax_benefit_system.parameters,
            "medicaid_ltss_countable_income",
            nonnegative=False,
        )
    finally:
        _base_sys_r30.variables.pop("oct_dated_adds_r29", None)
        _base_sys_r30.variables.pop("nov_helper_r29", None)
    assert list(nested_out) == pytest.approx([77.0, 42.0], abs=0.01)
    del sim_r29_ce, sim_r29_nested

    # --- Round-31 regressions (5 P1 + 5 code P2) ---
    # P1 #1: OK trust validity with $3,500 dated gross earnings + $4,000 explicit companion override + $3,500 QIT deposit -> invalid (True).
    sim_r31_ok = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_500.0},
                    "medicaid_ltss_gross_earned_income_override": {PERIOD: 4_000.0},
                    "medicaid_ltss_earned_income_deposited_to_qit": {PERIOD: 3_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(
        sim_r31_ok.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )
    del sim_r31_ok

    # P1 #2: MD identity reform with explicit individual input ($3,300) OR companion override ($3,300) still fails at $3,000 care.
    sim_r31_md_id = Simulation(
        reform=_MdPureIdentityReformR29,
        situation={
            "people": {
                "p_dir": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 3_300.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
                "p_ov": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_income_override": {
                        PERIOD: 3_300.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_dir"]},
                "m2": {"members": ["p_ov"]},
            },
            "households": {
                "h1": {"members": ["p_dir"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_ov"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r31_md_id.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]
    del sim_r31_md_id

    # P1 #3: Per-row MD passthrough keeps unchanged applicant PASS at $2,880 care even when a peer is increased by 1 cent.
    class _MdPeerCentReformR31(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD peer one-cent reform R31"

                def formula(person, period, parameters):
                    base = person("medicaid_ltss_individual_countable_income", period)
                    return np.where(base > 3_100.0, base + 0.01, base)

            self.replace_variable(medicaid_ltss_countable_income)

    sim_r31_peer = Simulation(
        reform=_MdPeerCentReformR31,
        situation={
            "people": {
                "p_unch": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_880.0},
                },
                "p_chg": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_091.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_unch"]},
                "m2": {"members": ["p_chg"]},
            },
            "households": {
                "h1": {"members": ["p_unch"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_chg"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r31_peer.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r31_peer

    # P1 #4: MD bank interest ($100) + federally countable dividends ($100) -> $100 exclusion (not $200) -> $2,771 > $2,750 FAIL.
    # P1 #5: Equivalent July keys ("2026-07" source $3k vs "month:2026-07" companion $2.5k) preserve companion $2,500 -> FAIL at $2,100 care.
    # P2 #5: Pre-2026 direct MMMNA and individual countable income ($2,500 in 2025-07) stay $2,500 (not $0).
    sim_r31_md_misc = Simulation(
        situation={
            "people": {
                "p_bank": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 100.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
                },
                "p_key": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_community_spouse_countable_income": {PERIOD: 0.0},
                    "md_medicaid_ltss_income_made_available_to_spouse": {
                        PERIOD: 3_000.0
                    },
                    "medicaid_ltss_mmmna": {"2026-07": 3_000.0},
                    "medicaid_ltss_mmmna_override": {"month:2026-07": 2_500.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_800.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_100.0},
                },
                "p_pre26": {
                    "age": {"2025": 75, YEAR: 75},
                    "medicaid_ltss_mmmna": {"2025-07": 2_500.0},
                    "medicaid_ltss_individual_countable_income": {"2025-07": 2_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_bank"]},
                "m2": {"members": ["p_key"]},
                "m3": {"members": ["p_pre26"]},
            },
            "households": {
                "h1": {"members": ["p_bank"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_key"], "state_code": {YEAR: "MD"}},
                "h3": {
                    "members": ["p_pre26"],
                    "state_code": {"2025": "MD", YEAR: "MD"},
                },
            },
        }
    )
    assert not bool(
        sim_r31_md_misc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    assert not bool(
        sim_r31_md_misc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )
    assert float(
        sim_r31_md_misc.calculate("medicaid_ltss_mmmna", "2025-07")[2]
    ) == pytest.approx(2_500.0, abs=0.01)
    assert float(
        sim_r31_md_misc.calculate(
            "medicaid_ltss_individual_countable_income", "2025-07"
        )[2]
    ) == pytest.approx(2_500.0, abs=0.01)
    del sim_r31_md_misc

    # P2 #1-#4: Household proxy fixes (bool count >= 2 -> [17, 42]; scalar param in adds;
    # annual FLOW / 12 + July abolition + monthly STOCK Dec read; all-false defined_for skips formula).
    class _HhProxyFixesR31(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter
            from policyengine_core.periods import YEAR as PE_YEAR
            from policyengine_core.variables import QuantityType
            from policyengine_us.entities import Household

            class hh_flag_r31(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                default_value = False
                label = "Member bool flag R31"

            class hh_bool_cnt_r31(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH bool count check R31"

                def formula(household, period, parameters):
                    return np.where(household("hh_flag_r31", period) >= 2, 42.0, 0.0)

            class hh_flow_ann_r31(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                label = "HH annual flow R31"

                def formula(household, period, parameters):
                    return np.full(household.count, 24.0, dtype=np.float32)

            class hh_stock_mo_r31(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = 0.0
                label = "HH monthly stock R31"

            class hh_adds_stock_param_r31(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                adds = [
                    "hh_stock_mo_r31",
                    "gov.hhs.medicaid.eligibility.long_term_care.financial.md.medically_needy.personal_needs_allowance",
                ]
                label = "HH adds monthly stock and scalar param R31"

            class hh_never_r31(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                default_value = False
                label = "All false mask R31"

            class hh_guarded_r31(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                defined_for = "hh_never_r31"
                default_value = 5.0
                label = "All false defined_for R31"

                def formula(household, period, parameters):
                    return parameters(period).nonexistent_param_should_not_run

            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "CI calling HH proxy cases R31"

                def formula(person, period, parameters):
                    return (
                        person.household("hh_bool_cnt_r31", period)
                        + person.household("hh_flow_ann_r31", period)
                        + person.household("hh_adds_stock_param_r31", period.this_year)
                        + person.household("hh_guarded_r31", period)
                    )

            for cls in (
                hh_flag_r31,
                hh_bool_cnt_r31,
                hh_flow_ann_r31,
                hh_stock_mo_r31,
                hh_adds_stock_param_r31,
                hh_never_r31,
                hh_guarded_r31,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.replace_variable(medicaid_ltss_countable_income)
            if "hh_flow_ann_r31" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "hh_flow_ann_r31",
                    Parameter(
                        "gov.abolitions.hh_flow_ann_r31",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-07-01": True,
                            }
                        },
                    ),
                )

    sim_r31_hh = Simulation(
        reform=_HhProxyFixesR31,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "hh_flag_r31": {"2026-06": True, "2026-08": True},
                },
                "b": {
                    "age": {YEAR: 75},
                    "hh_flag_r31": {"2026-06": True, "2026-08": True},
                },
            },
            "marital_units": {"m1": {"members": ["a", "b"]}},
            "households": {
                "h1": {
                    "members": ["a", "b"],
                    "state_code": {YEAR: "MD"},
                    "hh_stock_mo_r31": {"2026-01": 10.0, "2026-12": 30.0},
                }
            },
        },
    )
    # June: 42 (2 true flags) + 2 ($24/12 flow) + (30 Dec stock + 106 Jan-1 MD PNA) + 5 default = 185.
    # August: 42 + 0 (abolished Jul 1) + 136 + 5 = 183.
    out_jun = eval_reformed_sparse_var_core(
        sim_r31_hh.populations["person"],
        periods.period("2026-06"),
        sim_r31_hh.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
    )
    out_aug = eval_reformed_sparse_var_core(
        sim_r31_hh.populations["person"],
        periods.period("2026-08"),
        sim_r31_hh.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
    )
    assert list(out_jun) == pytest.approx([185.0, 185.0], abs=0.01)
    assert list(out_aug) == pytest.approx([183.0, 183.0], abs=0.01)
    del sim_r31_hh

    # === Batch 10 Round-32 Regressions (all 4 P1 + 3 P2 from R31) ===
    # 1. P1 #1: Null companion entries never discard valid dated direct inputs
    # (OK earnings + QIT, MMMNA, CSRA, individual countable income).
    sim_r32_null = Simulation(
        situation={
            "people": {
                "ok_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_gross_earned_income_override": {PERIOD: None},
                    "medicaid_ltss_earned_income_deposited_to_qit": {PERIOD: 3_500.0},
                    "medicaid_ltss_mmmna": {PERIOD: 3_100.0},
                    "medicaid_ltss_mmmna_override": {PERIOD: None},
                    "medicaid_ltss_csra": {PERIOD: 75_000.0},
                    "medicaid_ltss_csra_override": {PERIOD: None},
                    "medicaid_ltss_individual_countable_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_individual_countable_income_override": {
                        PERIOD: None
                    },
                }
            },
            "marital_units": {"m": {"members": ["ok_p"]}},
            "households": {"h": {"members": ["ok_p"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert float(
        sim_r32_null.calculate("medicaid_ltss_gross_earned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert bool(
        sim_r32_null.calculate("ok_medicaid_ltss_income_trust_invalid", PERIOD)[0]
    )
    assert float(
        sim_r32_null.calculate("medicaid_ltss_mmmna", PERIOD)[0]
    ) == pytest.approx(3_100.0)
    assert float(
        sim_r32_null.calculate("medicaid_ltss_csra", PERIOD)[0]
    ) == pytest.approx(75_000.0)
    assert float(
        sim_r32_null.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_500.0)
    del sim_r32_null

    # 2. P1 #2: Pure aggregate identity reform honors both forms of June individual
    # override when tracking MD's 6-month $200 irregular-income cap
    # (COMAR 10.09.24.07J(15)(a) and CMS-approved MD-09-03 item 8; .07J(26)
    # governs interest from specified accounts).
    sim_r32_md_jun = Simulation(
        reform=_MdPureIdentityReformR29,
        situation={
            "people": {
                "p_dir": {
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
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income": {"2026-06": 3_000.0},
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
                "p_ov": {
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
                        "2026-06": 3_000.0,
                        PERIOD: 3_000.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income_override": {
                        "2026-06": 3_000.0
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_dir"]},
                "m2": {"members": ["p_ov"]},
            },
            "households": {
                "h": {"members": ["p_dir", "p_ov"], "state_code": {YEAR: "MD"}}
            },
        },
    )
    assert list(
        sim_r32_md_jun.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]
    del sim_r32_md_jun

    # 3. P1 #3: MD per-row passthrough is spelling-independent (variable name via constant).
    _IND_CI_CONST_R32 = "medicaid_ltss_individual_countable_income"

    class _MdConstMixedReformR32(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    base = person(_IND_CI_CONST_R32, period)
                    age = person("age", period.this_year)
                    return np.where(age >= 80, base + 0.01, base)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r32_pt = Simulation(
        reform=_MdConstMixedReformR32,
        situation={
            "people": {
                "p_keep": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        PERIOD: 200.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_840.0},
                },
                "p_mod": {
                    "age": {YEAR: 82},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        PERIOD: 200.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_840.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_keep"]},
                "m2": {"members": ["p_mod"]},
            },
            "households": {
                "h": {"members": ["p_keep", "p_mod"], "state_code": {YEAR: "MD"}}
            },
        },
    )
    assert list(
        sim_r32_pt.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r32_pt

    # 4. P1 #4: MD federally countable bank interest ($100) and federally excluded
    # dividends ($100) apply independently ($2,671 <= $2,750 PASS), while overlapping
    # federally excluded bank interest still applies once ($2,771 > $2,750 FAIL).
    sim_r32_bank = Simulation(
        situation={
            "people": {
                "p_indep": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 100.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "md_medicaid_ltss_excluded_bank_interest_overlapping_federal_exclusion": {
                        PERIOD: 0.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
                },
                "p_ovl": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 100.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 0.0
                    },
                    "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_indep"]},
                "m2": {"members": ["p_ovl"]},
            },
            "households": {
                "h": {"members": ["p_indep", "p_ovl"], "state_code": {YEAR: "MD"}}
            },
        }
    )
    assert list(
        sim_r32_bank.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r32_bank

    # 5. P2 #7: July 2025 axes preserve direct MMMNA and individual countable income.
    for v_ax25 in ("medicaid_ltss_mmmna", "medicaid_ltss_individual_countable_income"):
        sim_ax25 = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {"2025": 75},
                        "is_ssi_aged_blind_disabled": {"2025": True},
                        "medicaid_ltss_setting": {"2025-07": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2025-07": "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {
                            "2025-07": 1
                        },
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {"2025": "MD"}}},
                "axes": [
                    [
                        {
                            "name": v_ax25,
                            "count": 2,
                            "min": 2_500.0,
                            "max": 2_600.0,
                            "period": "2025-07",
                        }
                    ]
                ],
            }
        )
        assert list(sim_ax25.calculate(v_ax25, "2025-07")) == pytest.approx(
            [2_500.0, 2_600.0]
        )
        del sim_ax25

    # 6. P2 #5 & #6: Household sparse proxy converts annual FLOW defaults ($24 -> $2)
    # on all-false defined_for masks, reads rolling-year STOCK at last contained month
    # (June $70, not Dec $30), and honors requested-year abolition ($0).
    class _HhProxyFixesR32(Reform):
        def apply(self):
            class hh_false_r32(Variable):
                label = "HH false flag R32"
                value_type = bool
                entity = Household
                definition_period = YEAR_UNIT
                default_value = False

                def formula(household, period, parameters):
                    return np.zeros(household.count, dtype=bool)

            class hh_flow_df_r32(Variable):
                label = "HH annual flow with all-false defined_for R32"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.FLOW
                default_value = 24.0
                defined_for = "hh_false_r32"

                def formula(household, period, parameters):
                    return np.full(household.count, 120.0, dtype=np.float32)

            class hh_stock_mo_r32(Variable):
                label = "HH monthly stock R32"
                value_type = float
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = 0.0

            class hh_stock_roll_r32(Variable):
                label = "HH rolling year stock adds R32"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                adds = ["hh_stock_mo_r32"]

            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return person.household(
                        "hh_flow_df_r32", period
                    ) + person.household("hh_stock_roll_r32", "year:2026-07")

            for cls in (
                hh_false_r32,
                hh_flow_df_r32,
                hh_stock_mo_r32,
                hh_stock_roll_r32,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_countable_income)

    sim_r32_hh = Simulation(
        reform=_HhProxyFixesR32,
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "MD"},
                    "hh_stock_mo_r32": {"2026-12": 30.0, "2027-06": 70.0},
                }
            },
        },
    )
    out_r32_hh = eval_reformed_sparse_var_core(
        sim_r32_hh.populations["person"],
        periods.period(PERIOD),
        sim_r32_hh.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
        called_vars=set(),
    )
    assert list(out_r32_hh) == pytest.approx([72.0], abs=0.01)

    # Round-33 P1 #1, P1 #2, P2 #3, P2 #4 regressions:
    # (a) Declarative MD identity reform adds=["medicaid_ltss_individual_countable_income"]
    # preserves exact cent-boundary seasonal & ABD results and June lookback at $3,000.11.
    class _MdDeclIdentityR33(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                adds = ["medicaid_ltss_individual_countable_income"]

            self.update_variable(medicaid_ltss_countable_income)

    sim_r33_decl = Simulation(
        reform=_MdDeclIdentityR33,
        situation={
            "people": {
                "p_seas": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "md_medicaid_ltss_annual_seasonal_or_irregular_earned_income": {
                        YEAR: 12_000.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
                "p_abd": {
                    "age": {YEAR: 70},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.11},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_900.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_seas"]},
                "m2": {"members": ["p_abd"]},
            },
            "households": {
                "h1": {"members": ["p_seas"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_abd"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(sim_r33_decl.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        False,
        True,
    ]
    del sim_r33_decl

    # (b) Round-34 P1 #1, P1 #2, & P2 #1-#3 regressions:
    # (b1) LA 17.5yo admission-month parental deeming stays UNMODELED / False when an
    # unrelated person supplies a historical birth_year ({2025: 1950}).
    sim_r34_la = Simulation(
        situation={
            "people": {
                "minor": {
                    "monthly_age": {PERIOD: 17.5},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "la_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                },
                "other": {"birth_year": {"2025": 1950}, "age": {YEAR: 76}},
            },
            "marital_units": {
                "m1": {"members": ["minor"]},
                "m2": {"members": ["other"]},
            },
            "households": {
                "h1": {"members": ["minor"], "state_code": {YEAR: "LA"}},
                "h2": {"members": ["other"], "state_code": {YEAR: "LA"}},
            },
        }
    )
    assert (
        sim_r34_la.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        sim_r34_la.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del sim_r34_la

    # (b2) MD reformed gross unearned income returning $2,800 + medicaid_ltss_interest_income
    # retains the $100 federal interest exclusion ($2,671 <= $2,750 -> True), while a
    # $3,000 control omitting interest still fails (False).
    class _MdRefIncIntR34(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD reformed gross unearned including interest R34"

                def formula(person, period, parameters):
                    return 2_800.0 + person("medicaid_ltss_interest_income", period)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    class _MdRefNoIntR34(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "MD reformed gross unearned omitting interest R34"

                def formula(person, period, parameters):
                    return np.full(person.count, 3_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    _md_ref_sit_r34 = {
        "people": {
            "p": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "taxable_interest_income": {YEAR: 1_200.0},
                "tax_exempt_interest_income": {YEAR: 1_200.0},
                "medicaid_ltss_countable_interest_and_dividend_income": {PERIOD: 100.0},
                "md_medicaid_ltss_excluded_bank_interest": {PERIOD: 100.0},
                "md_medicaid_ltss_excluded_bank_interest_overlapping_federal_exclusion": {
                    PERIOD: 0.0
                },
                "medicaid_ltss_cost_of_care": {PERIOD: 2_750.0},
            }
        },
        "marital_units": {"m": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
    }
    _s34_inc = Simulation(reform=_MdRefIncIntR34, situation=_md_ref_sit_r34)
    _s34_no = Simulation(reform=_MdRefNoIntR34, situation=_md_ref_sit_r34)
    assert (
        bool(_s34_inc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    )
    assert (
        bool(_s34_no.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )
    del _s34_inc, _s34_no

    # Round-35 P1 #1: LA admission-month parental deeming enforces birth_year
    # via set_input AND simulation axes identically to situation input.
    _la_r35_base = {
        "is_ssi_disabled": {YEAR: True},
        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
        "medicaid_ltss_waiver": {PERIOD: "NONE"},
        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
        "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
    }
    _s35_la_set = Simulation(
        situation={
            "people": {"p": dict(_la_r35_base)},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
        }
    )
    _s35_la_set.set_input("birth_year", YEAR, [2009])
    _pw35_set = _s35_la_set.calculate("medicaid_ltss_financial_pathway", PERIOD)
    assert bool((_pw35_set == _pw35_set.possible_values.UNMODELED)[0])
    assert (
        bool(
            _s35_la_set.calculate(
                "is_medicaid_ltss_financial_threshold_eligible", PERIOD
            )[0]
        )
        is False
    )
    _s35_la_ax = Simulation(
        situation={
            "people": {"p": dict(_la_r35_base)},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "LA"}}},
            "axes": [
                [
                    {
                        "name": "birth_year",
                        "period": YEAR,
                        "min": 2009,
                        "max": 2009,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    _pw35_ax = _s35_la_ax.calculate("medicaid_ltss_financial_pathway", PERIOD)
    assert bool(np.all(_pw35_ax == _pw35_ax.possible_values.UNMODELED))
    assert list(
        _s35_la_ax.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [False, False]
    del _s35_la_set, _s35_la_ax

    # Round-35 P1 #2: MD federal interest exclusion is spelling-independent
    # (module-level constant) AND per-row vectorized.
    _R35_INT_VAR = "medicaid_ltss_interest_income"

    class _MdRefConstIntR35(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "MD reformed gross unearned via constant var name R35"

                def formula(person, period, parameters):
                    return 2_800.0 + person(_R35_INT_VAR, period)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    class _MdRefVecIntR35(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "MD vectorized per-row interest reform R35"

                def formula(person, period, parameters):
                    return np.where(
                        person("age", period.this_year) >= 75,
                        2_800.0 + person("medicaid_ltss_interest_income", period),
                        3_000.0,
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    _s35_ci = Simulation(reform=_MdRefConstIntR35, situation=_md_ref_sit_r34)
    assert (
        bool(_s35_ci.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    )
    _s35_vi = Simulation(
        reform=_MdRefVecIntR35,
        situation={
            "people": {
                "p1": dict(_md_ref_sit_r34["people"]["p"]),
                "p2": {**_md_ref_sit_r34["people"]["p"], "age": {YEAR: 70}},
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        _s35_vi.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del _s35_ci, _s35_vi

    # Round-35 P2 #1: Sparse Household reads preserve neutralized integer FLOW
    # defaults (5, not 5/12) AND neutralized Household enums (EnumArray).
    from policyengine_core.enums import Enum as _PeEnum35

    _StateCode35 = (
        Simulation(
            situation={
                "people": {"p": {"age": {YEAR: 75}}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
            }
        )
        .tax_benefit_system.variables["state_code"]
        .possible_values
    )

    class _MdNeutHhR35(Reform):
        def apply(self):
            class test_r35_hh_int_flow(Variable):
                value_type = int
                entity = Household
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                default_value = 5
                label = "Test R35 HH int flow"

                def formula(household, period, parameters):
                    return 99

            class test_r35_hh_enum(Variable):
                value_type = _PeEnum35
                possible_values = _StateCode35
                entity = Household
                definition_period = PE_YEAR
                default_value = _StateCode35.CA
                label = "Test R35 HH enum"

                def formula(household, period, parameters):
                    return _StateCode35.MD

            class test_r35_hh_gate(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "Test R35 HH gate"

                def formula(household, period, parameters):
                    return (household("test_r35_hh_int_flow", period) >= 1) & (
                        household("test_r35_hh_enum", period) == _StateCode35.CA
                    )

            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "test_r35_hh_gate"
                label = "Test R35 MD MN expenses"

                def formula(person, period, parameters):
                    return 500.0

            for _vc in (test_r35_hh_int_flow, test_r35_hh_enum, test_r35_hh_gate):
                if _vc.__name__ not in self.variables:
                    self.add_variable(_vc)
            self.update_variable(medicaid_ltss_medically_needy_expenses)
            self.neutralize_variable("test_r35_hh_int_flow")
            self.neutralize_variable("test_r35_hh_enum")

    _s35_nh = Simulation(
        reform=_MdNeutHhR35,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_400.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
                "p_dir": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 100.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_400.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p"]},
                "m2": {"members": ["p_dir"]},
            },
            "households": {
                "h1": {"members": ["p"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p_dir"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(_s35_nh.calculate("test_r35_hh_gate", PERIOD).astype(bool)) == [
        True,
        True,
    ]
    _r35_sp_exp = eval_reformed_sparse_var_core(
        _s35_nh.populations["person"],
        PERIOD,
        _s35_nh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
        branch_name="default",
    )
    assert list(_r35_sp_exp) == pytest.approx([500.0, 100.0], abs=0.01)
    del _s35_nh

    # (b3) Declarative adds-based MD identity reform at $3,000.11 preserves June lookback.
    sim_r34_dec_jun = Simulation(
        reform=_MdDeclIdentityR33,
        situation={
            "people": {
                "p_dir": {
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
                        "2026-06": 3_000.11,
                        PERIOD: 3_000.11,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income": {"2026-06": 3_000.11},
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
                "p_ov": {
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
                        "2026-06": 3_000.11,
                        PERIOD: 3_000.11,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-06": 200.0,
                        PERIOD: 200.0,
                    },
                    "medicaid_ltss_individual_countable_income_override": {
                        "2026-06": 3_000.11
                    },
                    "medicaid_ltss_cost_of_care": {
                        "2026-06": 3_000.0,
                        PERIOD: 2_800.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_dir"]},
                "m2": {"members": ["p_ov"]},
            },
            "households": {
                "h": {"members": ["p_dir", "p_ov"], "state_code": {YEAR: "MD"}}
            },
        },
    )
    assert list(
        sim_r34_dec_jun.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    ) == [True, True]
    del sim_r34_dec_jun

    # (c) Sparse Household proxy via computed Household defined_for gate preserves
    # exact float64 5/12 conversion, skips neutralized Household gate formulas, and
    # aggregates neutralized Person Boolean True defaults across members (2.0).
    from policyengine_us.model_api import TaxUnit

    class _HhCrossEntityR33(Reform):
        def apply(self):
            class _r33_hh_gate(Variable):
                label = "R33 HH gate"
                value_type = bool
                entity = Household
                definition_period = YEAR_UNIT
                default_value = False

            class _r33_hh_gate_true(Variable):
                label = "R33 HH gate true"
                value_type = bool
                entity = Household
                definition_period = YEAR_UNIT
                default_value = True

            class _r33_int_flow(Variable):
                label = "R33 annual int flow"
                value_type = int
                entity = Household
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.FLOW
                defined_for = "_r33_hh_gate"
                default_value = 5

                def formula(household, period, parameters):
                    return household.filled_array(99)

            class _r33_tu_stock(Variable):
                label = "R33 TU stock"
                value_type = float
                entity = TaxUnit
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = 42.0

                def formula(tax_unit, period, parameters):
                    return tax_unit.filled_array(42.0)

            class _r33_hh_tu_adds(Variable):
                label = "R33 HH TU adds"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                adds = ["_r33_tu_stock"]
                defined_for = "_r33_hh_gate_true"

            class _r33_p_abol(Variable):
                label = "R33 P abolished"
                value_type = bool
                entity = Person
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                default_value = True

                def formula(person, period, parameters):
                    return np.zeros(person.count, dtype=bool)

            class _r33_hh_p_adds(Variable):
                label = "R33 HH P adds"
                value_type = float
                entity = Household
                definition_period = YEAR_UNIT
                adds = ["_r33_p_abol"]
                defined_for = "_r33_hh_gate_true"

            class _r34_hh_neut_gate(Variable):
                label = "R34 neutralized HH gate"
                value_type = bool
                entity = Household
                definition_period = MONTH
                default_value = False

                def formula(household, period, parameters):
                    return np.ones(household.count, dtype=bool)

            class _r34_hh_computed_df(Variable):
                label = "R34 computed HH defined_for gate"
                value_type = bool
                entity = Household
                definition_period = MONTH

                def formula(household, period, parameters):
                    return (
                        (household("_r33_int_flow", period) >= np.float64(5 / 12))
                        & (~household("_r34_hh_neut_gate", period))
                        & (household("_r33_hh_tu_adds", period.this_year) == 42.0)
                        & (household("_r33_hh_p_adds", period.this_year) == 2.0)
                    )

            class medicaid_ltss_individual_countable_income(Variable):
                label = "R33 reformed ind CI"
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "_r34_hh_computed_df"

                def formula(person, period, parameters):
                    return np.full(person.count, 1_052.0, dtype=np.float32)

            for cls in (
                _r33_hh_gate,
                _r33_hh_gate_true,
                _r33_int_flow,
                _r33_tu_stock,
                _r33_hh_tu_adds,
                _r33_p_abol,
                _r33_hh_p_adds,
                _r34_hh_neut_gate,
                _r34_hh_computed_df,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.neutralize_variable("_r33_p_abol")
            self.neutralize_variable("_r34_hh_neut_gate")
            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_r33_hh = Simulation(
        reform=_HhCrossEntityR33,
        situation={
            "people": {"p1": {"age": {YEAR: 70}}, "p2": {"age": {YEAR: 70}}},
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "households": {"h1": {"members": ["p1", "p2"], "state_code": {YEAR: "MD"}}},
        },
    )
    out_r33_hh = eval_reformed_sparse_var_core(
        sim_r33_hh.populations["person"],
        periods.period(PERIOD),
        sim_r33_hh.tax_benefit_system.parameters,
        "medicaid_ltss_individual_countable_income",
        nonnegative=False,
        called_vars=set(),
    )
    assert list(out_r33_hh) == pytest.approx([1_052.0, 1_052.0], abs=0.01)
    del sim_r33_hh
    del sim_r32_hh

    class _HhProxyAbolR32(Reform):
        def apply(self):
            if "hh_stock_mo_r32" not in self.parameters.gov.abolitions.children:
                self.parameters.gov.abolitions.add_child(
                    "hh_stock_mo_r32",
                    Parameter(
                        "gov.abolitions.hh_stock_mo_r32",
                        data={
                            "values": {
                                "0000-01-01": False,
                                "2026-01-01": True,
                                "2027-01-01": False,
                            }
                        },
                    ),
                )

    sim_r32_ab = Simulation(
        reform=(_HhProxyFixesR32, _HhProxyAbolR32),
        situation={
            "people": {"p": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["p"]}},
            "households": {
                "h": {
                    "members": ["p"],
                    "state_code": {YEAR: "MD"},
                    "hh_stock_mo_r32": {"2026-12": 30.0, "2027-06": 90.0},
                }
            },
        },
    )
    out_r32_ab = eval_reformed_sparse_var_core(
        sim_r32_ab.populations["person"],
        periods.period(PERIOD),
        sim_r32_ab.tax_benefit_system.parameters,
        "medicaid_ltss_countable_income",
        nonnegative=False,
        called_vars=set(),
    )
    assert list(out_r32_ab) == pytest.approx([2.0], abs=0.01)
    del sim_r32_ab

    # Round-36 regressions (7 P1 / 3 P2): mixed direct+reformed CSRA, LA
    # historical 2025 birth_year/bm/bd + explicit CSRA vs prior_award residual,
    # MD ordinary dividends / exact cents / missing -1 / upstream ssi_unearned
    # reform, and sparse HH computed Enum, Dec STOCK, and negative bool adds.
    class _MdCsraRefR36(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_csra)

    sim_r36_csra = Simulation(
        reform=_MdCsraRefR36,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra": {PERIOD: 20_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 20_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 50_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    assert list(
        sim_r36_csra.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]
    # Round-37 P1 #2: Maryland pathway must also see the mixed reformed CSRA
    # ($50,000 -> $2,000 countable resources -> SPECIAL_INCOME).
    assert list(
        sim_r36_csra.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r36_csra

    # Round-37 P1 #1: Mixed direct + reformed CSRA must enforce defined_for.
    class _MdCsraDefinedForRefR37(Reform):
        def apply(self):
            class md_csra_gate_r37(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "MD CSRA gate R37"
                default_value = False

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "md_csra_gate_r37"

                def formula(person, period, parameters):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            if "md_csra_gate_r37" not in self.variables:
                self.add_variable(md_csra_gate_r37)
            self.update_variable(medicaid_ltss_csra)

    sim_r37_df_csra = Simulation(
        reform=_MdCsraDefinedForRefR37,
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
                    "medicaid_ltss_csra": {PERIOD: 20_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 20_000.0
                    },
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        PERIOD: True
                    },
                    "md_csra_gate_r37": {PERIOD: False},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        PERIOD: 50_000.0
                    },
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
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
        sim_r37_df_csra.calculate(
            "medicaid_ltss_csra_resource_eligible", PERIOD
        ).astype(bool)
    ) == [True, False]
    assert list(
        sim_r37_df_csra.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    del sim_r37_df_csra

    class _MdDivRefR36(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return (
                        2_900.0
                        + person("ordinary_dividend_income", period.this_year) / 12.0
                    )

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r36_div = Simulation(
        reform=_MdDivRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ordinary_dividend_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert bool(sim_r36_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_div

    class _MdCentsRefR36(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return 2_900.10 + person("medicaid_ltss_interest_income", period)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r36_cts = Simulation(
        reform=_MdCentsRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 1_201.56},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_771.10},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert bool(sim_r36_cts.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_cts

    class _MdMissRepRefR36(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    r = person("medicaid_ltss_reported_interest_income", period)
                    return np.where(r >= 0, 2_800.0 + r, 3_000.0)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r36_mr = Simulation(
        reform=_MdMissRepRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(sim_r36_mr.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_mr

    class _MdUpRefR36(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR

                def formula(person, period, parameters):
                    return np.full(person.count, 36_000.0, dtype=np.float32)

            self.update_variable(ssi_unearned_income)

    sim_r36_up = Simulation(
        reform=_MdUpRefR36,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(sim_r36_up.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r36_up

    # Round-37 P1 #4: Parameter-only reform to gov.ssa.ssi.income.sources.unearned
    # must activate MD interest/dividend probe so omitted interest is not deducted.
    _md_param_ref_r37 = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.unearned": {
                "2026-01-01.2026-12-31": ["pension_income"]
            }
        },
        country_id="us",
    )
    sim_r37_param = Simulation(
        reform=_md_param_ref_r37,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(
        sim_r37_param.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r37_param

    from policyengine_core.enums import Enum as _EnumR36

    class _TierEnumR36(_EnumR36):
        NONE = "None"
        HIGH = "High"

    class _SparseHhRefR36(Reform):
        def apply(self):
            class hh_enum_r36(Variable):
                value_type = _EnumR36
                possible_values = _TierEnumR36
                default_value = _TierEnumR36.NONE
                entity = Household
                definition_period = MONTH
                label = "HH enum R36"

                def formula(hh, period, parameters):
                    return np.full(hh.count, _TierEnumR36.HIGH)

            class hh_dec_stock_r36(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                label = "HH Dec stock R36"

                def formula(hh, period, parameters):
                    return np.full(hh.count, period.start.month == 12, dtype=bool)

            class hh_neg_src_r36(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH neg src R36"

                def formula(hh, period, parameters):
                    return np.full(hh.count, -1.0, dtype=np.float32)

            class hh_neg_bool_r36(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH neg bool R36"
                adds = ["hh_neg_src_r36"]

            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    ok = (
                        (person.household("hh_enum_r36", period) == _TierEnumR36.HIGH)
                        & person.household("hh_dec_stock_r36", period.this_year)
                        & person.household("hh_neg_bool_r36", period)
                    )
                    return np.where(ok, 500.0, 0.0).astype(np.float32)

            for cls in (
                hh_enum_r36,
                hh_dec_stock_r36,
                hh_neg_src_r36,
                hh_neg_bool_r36,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_r36_hh = Simulation(
        reform=_SparseHhRefR36,
        situation={
            "people": {
                "p1": {"age": {YEAR: 75}},
                "p2": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 100.0},
                },
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "MD"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "MD"}},
            },
        },
    )
    out_r36_hh = eval_reformed_sparse_var_core(
        sim_r36_hh.populations["person"],
        periods.period(PERIOD),
        sim_r36_hh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
    )
    assert list(out_r36_hh) == pytest.approx([500.0, 100.0], abs=0.01)
    del sim_r36_hh

    # Round-37 P2 #1-#4: Sparse Household proxy (masked EnumArray, annual input
    # with set_input=None on monthly STOCK, annual read of monthly $1 FLOW == $12,
    # defined_for > 0 gate, float32 Boolean adds 0.1+0.2-0.3==False, and direct
    # person.household("medicaid_ltss_mmmna", period) projection).
    class _SparseHhRefR37(Reform):
        def apply(self):
            class hh_gate_r37(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH gate R37"
                default_value = False

            class hh_neg_gate_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH neg gate R37"
                default_value = -1.0

                def formula(hh, period, parameters):
                    return np.full(hh.count, -1.0, dtype=np.float32)

            class hh_enum_masked_r37(Variable):
                value_type = _EnumR36
                possible_values = _TierEnumR36
                default_value = _TierEnumR36.NONE
                entity = Household
                definition_period = MONTH
                defined_for = "hh_gate_r37"
                label = "HH enum masked R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, _TierEnumR36.HIGH)

            class hh_neg_df_var_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                defined_for = "hh_neg_gate_r37"
                label = "HH neg defined_for R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 50.0, dtype=np.float32)

            class hh_stock_no_si_r37(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.STOCK
                set_input = None
                label = "HH stock set_input=None R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, period.start.month == 12, dtype=bool)

            class hh_flow_mo_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                quantity_type = QuantityType.FLOW
                label = "HH monthly flow R37"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 1.0, dtype=np.float32)

            class hh_f32_a_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH f32 a"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 0.1, dtype=np.float32)

            class hh_f32_b_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH f32 b"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 0.2, dtype=np.float32)

            class hh_f32_c_r37(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                label = "HH f32 c"

                def formula(hh, period, parameters):
                    return np.full(hh.count, 0.3, dtype=np.float32)

            class hh_f32_zero_bool_r37(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                label = "HH f32 zero bool R37"
                adds = ["hh_f32_a_r37", "hh_f32_b_r37"]
                subtracts = ["hh_f32_c_r37"]

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    return np.full(person.count, 500.0, dtype=np.float32)

            class medicaid_ltss_medically_needy_expenses(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    ok = (
                        (
                            person.household("hh_enum_masked_r37", period)
                            == _TierEnumR36.HIGH
                        )
                        & (~person.household("hh_stock_no_si_r37", period.this_year))
                        & (
                            np.abs(
                                person.household("hh_flow_mo_r37", period.this_year)
                                - 12.0
                            )
                            < 1e-4
                        )
                        & (person.household("hh_neg_df_var_r37", period) == 0.0)
                        & (~person.household("hh_f32_zero_bool_r37", period))
                    )
                    mmm = person.household("medicaid_ltss_mmmna", period)
                    return np.where(ok, mmm, 0.0).astype(np.float32)

            for cls in (
                hh_gate_r37,
                hh_neg_gate_r37,
                hh_enum_masked_r37,
                hh_neg_df_var_r37,
                hh_stock_no_si_r37,
                hh_flow_mo_r37,
                hh_f32_a_r37,
                hh_f32_b_r37,
                hh_f32_c_r37,
                hh_f32_zero_bool_r37,
            ):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_mmmna)
            self.update_variable(medicaid_ltss_medically_needy_expenses)

    sim_r37_hh = Simulation(
        reform=_SparseHhRefR37,
        situation={
            "people": {
                "p1": {"age": {YEAR: 75}},
                "p2": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_mmmna": {PERIOD: 100.0},
                },
            },
            "households": {
                "h1": {
                    "members": ["p1"],
                    "state_code": {YEAR: "MD"},
                    "hh_gate_r37": {PERIOD: True},
                    "hh_stock_no_si_r37": {YEAR: False},
                },
                "h2": {
                    "members": ["p2"],
                    "state_code": {YEAR: "MD"},
                    "hh_gate_r37": {PERIOD: False},
                    "hh_stock_no_si_r37": {YEAR: False},
                },
            },
        },
    )
    out_r37_hh = eval_reformed_sparse_var_core(
        sim_r37_hh.populations["person"],
        periods.period(PERIOD),
        sim_r37_hh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
    )
    assert list(out_r37_hh) == pytest.approx([500.0, 0.0], abs=0.01)
    # Also verify direct person.household("medicaid_ltss_mmmna") returns [500, 100] when both gates True.
    sim_r37_hh.set_input("hh_gate_r37", PERIOD, np.array([True, True]))
    out_r37_hh2 = eval_reformed_sparse_var_core(
        sim_r37_hh.populations["person"],
        periods.period(PERIOD),
        sim_r37_hh.tax_benefit_system.parameters,
        "medicaid_ltss_medically_needy_expenses",
    )
    assert list(out_r37_hh2) == pytest.approx([500.0, 100.0], abs=0.01)
    del sim_r37_hh

    # Round-38 regressions (all 7 Round-37 findings — 4 P1 / 3 P2):
    # (1) P1 #1: Mixed direct + reformed CSRA with 2-arg (person, period) formula AND declarative adds.
    class _Csra2ArgRefR38(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_csra)

    class _CsraAddsRefR38(Reform):
        def apply(self):
            class csra_add_src_r38(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                label = "CSRA adds source R38"

                def formula(person, period, parameters):
                    return np.full(person.count, 50_000.0, dtype=np.float32)

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                adds = ["csra_add_src_r38"]
                formula = None

            if "csra_add_src_r38" not in self.variables:
                self.add_variable(csra_add_src_r38)
            self.update_variable(medicaid_ltss_csra)

    _sit_csra_r38 = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_csra": {PERIOD: 50_000.0},
                "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                    PERIOD: 50_000.0
                },
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_is_initial_eligibility_determination": {PERIOD: True},
                "medicaid_ltss_individual_countable_resources": {PERIOD: 2_000.0},
                "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                    PERIOD: 50_000.0
                },
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "MD"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "MD"}},
        },
    }
    for _ref_c38 in (_Csra2ArgRefR38, _CsraAddsRefR38):
        _s38_c = Simulation(reform=_ref_c38, situation=_sit_csra_r38)
        assert list(
            _s38_c.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(
                bool
            )
        ) == [True, True]
        assert list(
            _s38_c.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
        ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
        del _s38_c

    # (2) P1 #2 & P1 #4: MD Jan-only pension-only SSI source reform omits interest AND full-year pension-only omits rental deduction.
    from policyengine_core.periods import instant

    class _MdJanOnlyPensionRefR38(Reform):
        def apply(self):
            def _mod(parameters):
                parameters.gov.ssa.ssi.income.sources.unearned.update(
                    start=instant("2026-01-01"),
                    stop=instant("2026-01-31"),
                    value=["pension_income"],
                )
                return parameters

            self.modify_parameters(_mod)

    class _MdFullYrPensionRefR38(Reform):
        def apply(self):
            def _mod(parameters):
                parameters.gov.ssa.ssi.income.sources.unearned.update(
                    period="2026", value=["pension_income"]
                )
                return parameters

            self.modify_parameters(_mod)

    _s38_jan_i = Simulation(
        reform=_MdJanOnlyPensionRefR38,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(_s38_jan_i.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del _s38_jan_i

    _s38_rent = Simulation(
        reform=_MdFullYrPensionRefR38,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "rental_income": {YEAR: 2_400.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert not bool(_s38_rent.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del _s38_rent

    # (3) P1 #3: MD jointly capped interest + dividends ($2,900 + min(int + div, $100)) credits full $100 -> True.
    class _MdJointCapIdRefR38(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    i_v = person("medicaid_ltss_interest_income", period)
                    d_v = person("medicaid_ltss_dividend_income", period)
                    return (2_900.0 + np.minimum(i_v + d_v, 100.0)).astype(np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    _s38_jcap = Simulation(
        reform=_MdJointCapIdRefR38,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_interest_income": {YEAR: 1_200.0},
                    "ordinary_dividend_income": {YEAR: 1_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MD"}}},
        },
    )
    assert bool(_s38_jcap.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del _s38_jcap

    # (4) P2 #1, #2, #3: Sparse Household proxy keyword period=, nested tax_unit.household(...) on 3 people/2 TUs,
    #     and annual Boolean Household FLOW summing 12 true months to 12.
    class _SparseHhP2RefR38(Reform):
        def apply(self):
            from policyengine_core.variables import QuantityType as _QT38
            from policyengine_us.entities import TaxUnit

            class hh_bool_flow_r38(Variable):
                value_type = bool
                entity = Household
                definition_period = MONTH
                quantity_type = _QT38.FLOW
                label = "HH bool flow R38"

                def formula(hh, period, parameters):
                    return np.ones(hh.count, dtype=bool)

            class tu_from_hh_r38(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = MONTH
                label = "TU from HH R38"

                def formula(tu, period, parameters):
                    return (
                        tu.household("hh_bool_flow_r38", period.this_year).astype(
                            np.float32
                        )
                        * 500.0
                    )

            class medicaid_ltss_mmmna(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH

                def formula(person, period, parameters):
                    kw_ok = person.household("hh_bool_flow_r38", period=period)
                    tu_v = person.tax_unit("tu_from_hh_r38", period)
                    return np.where(kw_ok, tu_v, 0.0).astype(np.float32)

            for cls in (hh_bool_flow_r38, tu_from_hh_r38):
                if cls.__name__ not in self.variables:
                    self.add_variable(cls)
            self.update_variable(medicaid_ltss_mmmna)

    _s38_hh = Simulation(
        reform=_SparseHhP2RefR38,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {"age": {YEAR: 75}},
                "c": {"age": {YEAR: 75}, "medicaid_ltss_mmmna": {PERIOD: 100.0}},
            },
            "tax_units": {
                "t1": {"members": ["a", "b"]},
                "t2": {"members": ["c"]},
            },
            "households": {
                "h1": {"members": ["a", "b", "c"], "state_code": {YEAR: "MD"}}
            },
        },
    )
    _out38_hh = eval_reformed_sparse_var_core(
        _s38_hh.populations["person"],
        periods.period(PERIOD),
        _s38_hh.tax_benefit_system.parameters,
        "medicaid_ltss_mmmna",
    )
    assert list(_out38_hh) == pytest.approx([6_000.0, 6_000.0, 100.0], abs=0.01)
    del _s38_hh
