import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_core.variables import Variable

from policyengine_us.entities import Person, SPMUnit
from policyengine_us.model_api import MONTH, USD
from policyengine_us.system import CountryTaxBenefitSystem


def _four_person_oct_2026_sit(extra_parent=None, extra_unit=None):
    parent = {
        "age": {2026: 35},
        "employment_income": {2026: 24_576.15},
        "alimony_income": {2026: 8_423.85},
        "weekly_hours_worked_before_lsr": {2026: 40},
    }
    if extra_parent:
        parent.update(extra_parent)
    unit = {
        "members": ["parent", "adult", "child", "sibling"],
        "spm_unit_pre_subsidy_childcare_expenses": {2026: 12_000},
    }
    if extra_unit:
        unit.update(extra_unit)
    return {
        "people": {
            "parent": parent,
            "adult": {"age": {2026: 34}, "weekly_hours_worked_before_lsr": {2026: 40}},
            "child": {
                "age": {2026: 4},
                "is_tax_unit_dependent": {2026: True},
                "childcare_hours_per_day": {2026: 8},
                "childcare_hours_per_week": {2026: 40},
                "ms_ccpp_provider_type": {"2026-10": "CENTER"},
            },
            "sibling": {"age": {2026: 8}, "is_tax_unit_dependent": {2026: True}},
        },
        "tax_units": {"tu": {"members": ["parent", "adult", "child", "sibling"]}},
        "spm_units": {"unit": unit},
        "households": {
            "hh": {
                "members": ["parent", "adult", "child", "sibling"],
                "state_code": {2026: "MS"},
                "county": {2026: "HINDS_COUNTY_MS"},
            }
        },
    }


def test_ms_ccpp_monthly_capital_gains_reform_with_midyear_abolition():
    class long_term_capital_gains(Variable):
        value_type = float
        entity = Person
        label = "Long-term capital gains"
        unit = USD
        definition_period = MONTH

        def formula(person, period, parameters):
            return person("long_term_capital_gains_before_response", period)

        def formula_2026_07_01(person, period, parameters):
            return 0

    reform = type(
        "MonthlyLTCG",
        (Reform,),
        {"apply": lambda self: self.replace_variable(long_term_capital_gains)},
    )
    sim = Simulation(
        tax_benefit_system=reform(CountryTaxBenefitSystem()),
        situation=_four_person_oct_2026_sit(
            extra_parent={"long_term_capital_gains_before_response": {2026: 12_000}}
        ),
    )
    assert sim.calculate("capital_gains", 2026)[0] == pytest.approx(6_000.0)
    assert sim.calculate("ms_ccpp_countable_income", "2026-10")[
        0
    ] * 12 == pytest.approx(39_000.0)
    assert sim.calculate("ms_ccpp", "2026-10")[0] == pytest.approx(503.75)


def test_ms_ccpp_unearned_sources_reform_with_spm_unit_variable():
    tbs_base = CountryTaxBenefitSystem()
    existing = list(
        tbs_base.parameters(
            "2026-10"
        ).gov.states.ms.dhs.ccpp.income.countable_income.unearned_sources
    )
    reform = Reform.from_dict(
        {
            "gov.states.ms.dhs.ccpp.income.countable_income.unearned_sources": {
                "2026-10-01.2100-12-31": existing + ["snap"]
            }
        },
        country_id="us",
    )
    sim = Simulation(
        tax_benefit_system=reform(CountryTaxBenefitSystem()),
        situation=_four_person_oct_2026_sit(extra_unit={"snap": {2026: 6_000}}),
    )
    assert sim.calculate("ms_ccpp_countable_income", "2026-10")[0] == pytest.approx(
        3_250.0
    )
    assert sim.calculate("ms_ccpp", "2026-10")[0] == pytest.approx(503.75)


def test_ms_ccpp_copay_waived_honors_monthly_spm_unit_fpg_reform():
    class spm_unit_fpg(Variable):
        value_type = float
        entity = SPMUnit
        label = "SPM unit federal poverty guideline"
        unit = USD
        definition_period = MONTH

    reform = type(
        "MonthlyFPG",
        (Reform,),
        {"apply": lambda self: self.replace_variable(spm_unit_fpg)},
    )
    fpg_by_month = {f"2026-{m:02d}": (4_900 if m <= 8 else 5_250) for m in range(1, 13)}
    sit = {
        "people": {
            "p1": {
                "age": {2026: 35},
                "employment_income": {2026: 20_000.04},
                "weekly_hours_worked_before_lsr": {2026: 40},
            },
            "p2": {
                "age": {2026: 34},
                "employment_income": {2026: 41_399.97},
                "weekly_hours_worked_before_lsr": {2026: 40},
            },
            "c1": {
                "age": {2026: 4},
                "is_tax_unit_dependent": {2026: True},
                "childcare_hours_per_day": {2026: 8},
                "childcare_hours_per_week": {2026: 40},
                "ms_ccpp_provider_type": {"2026-09": "CENTER"},
            },
            "c2": {"age": {2026: 6}, "is_tax_unit_dependent": {2026: True}},
            "c3": {"age": {2026: 7}, "is_tax_unit_dependent": {2026: True}},
            "c4": {"age": {2026: 8}, "is_tax_unit_dependent": {2026: True}},
            "c5": {"age": {2026: 9}, "is_tax_unit_dependent": {2026: True}},
            "c6": {"age": {2026: 10}, "is_tax_unit_dependent": {2026: True}},
            "c7": {"age": {2026: 11}, "is_tax_unit_dependent": {2026: True}},
        },
        "tax_units": {
            "u": {"members": ["p1", "p2", "c1", "c2", "c3", "c4", "c5", "c6", "c7"]}
        },
        "spm_units": {
            "u": {
                "members": ["p1", "p2", "c1", "c2", "c3", "c4", "c5", "c6", "c7"],
                "spm_unit_fpg": fpg_by_month,
                "spm_unit_pre_subsidy_childcare_expenses": {2026: 12_000},
            }
        },
        "households": {
            "h": {
                "members": ["p1", "p2", "c1", "c2", "c3", "c4", "c5", "c6", "c7"],
                "state_code": {2026: "MS"},
                "county": {2026: "HINDS_COUNTY_MS"},
            }
        },
    }
    sim = Simulation(
        tax_benefit_system=reform(CountryTaxBenefitSystem()), situation=sit
    )
    assert bool(sim.calculate("ms_ccpp_copay_waived", "2026-09")[0]) is True
    assert sim.calculate("ms_ccpp", "2026-09")[0] == pytest.approx(650.0)
