import numpy as np
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_core.variables import Variable

from policyengine_us.entities import Person
from policyengine_us.model_api import MONTH, USD
from policyengine_us.system import CountryTaxBenefitSystem


def _base_situation(wages=1_200, pension=0, childcare=0):
    unit = {"members": ["parent", "child"]}
    if childcare:
        unit["childcare_expenses"] = {2026: childcare}
    return {
        "people": {
            "parent": {
                "age": {2026: 30},
                "employment_income_before_lsr": {2026: wages},
                "pension_income": {2026: pension},
            },
            "child": {"age": {2026: 5}},
        },
        "spm_units": {"unit": unit},
        "households": {
            "household": {
                "members": ["parent", "child"],
                "state_code": {2026: "AL"},
            }
        },
    }


def test_al_tanf_warmed_branch_override_and_parent_isolation():
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation=_base_situation(wages=1_200),
    )
    assert sim.calculate("al_tanf", "2026-01")[0] == pytest.approx(234.0)

    branch = sim.get_branch("high_gross")
    branch.set_input("tanf_gross_earned_income", "2026-01", [1_000.0, 0.0])
    assert branch.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)
    assert sim.calculate("al_tanf", "2026-01")[0] == pytest.approx(234.0)


def test_al_tanf_honors_neutralize_and_abolition_reforms():
    neutralize_reform = type(
        "NeutralizeTanfGrossEarned",
        (Reform,),
        {"apply": lambda self: self.neutralize_variable("tanf_gross_earned_income")},
    )
    sim_neutral = Simulation(
        tax_benefit_system=neutralize_reform(CountryTaxBenefitSystem()),
        situation=_base_situation(wages=1_200),
    )
    assert sim_neutral.calculate("al_tanf", "2026-01")[0] == pytest.approx(304.0)

    abolish_reform = Reform.from_dict(
        {"gov.abolitions.tanf_gross_earned_income": {"2026-01-01.2100-12-31": True}},
        country_id="us",
    )
    sim_abolished = Simulation(
        tax_benefit_system=abolish_reform(CountryTaxBenefitSystem()),
        situation=_base_situation(wages=1_200),
    )
    assert sim_abolished.calculate("al_tanf", "2026-01")[0] == pytest.approx(304.0)


def test_al_tanf_preserves_deduction_precision_under_custom_gross_earnings_reform():
    class tanf_gross_earned_income(Variable):
        value_type = float
        entity = Person
        label = "TANF gross earned income"
        unit = USD
        definition_period = MONTH

        def formula(person, period, parameters):
            return person("employment_income_before_lsr", period)

    replace_reform = type(
        "ReplaceTanfGrossEarned",
        (Reform,),
        {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
    )
    cases = [
        (5_031.40, 12, 0, 10.0),
        (5_021.40, 19, 0, 10.0),
        (65_537.80, 0, 42_342.41, 10.0),
        (65_536.16, 0, 42_341.36, 0.0),
        (98_311.40, 0, 65_284.00, 10.0),
        (98_311.39, 0, 65_284.00, 0.0),
    ]
    tbs = replace_reform(CountryTaxBenefitSystem())
    for wages, pension, childcare, expected in cases:
        sim = Simulation(
            tax_benefit_system=tbs,
            situation=_base_situation(
                wages=wages, pension=pension, childcare=childcare
            ),
        )
        assert sim.calculate("al_tanf", "2026-01")[0] == pytest.approx(expected)


def test_al_tanf_float32_monthly_and_high_dollar_annual_overrides():
    tbs = CountryTaxBenefitSystem()
    # Direct float32 monthly override preserves exact cent work deduction ($125.72 -> $10).
    sim_f32 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=0, pension=14),
    )
    sim_f32.set_input(
        "tanf_gross_earned_income",
        "2026-01",
        np.array([419.05, 0.0], dtype=np.float32),
    )
    assert sim_f32.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)

    # Annual overrides preserve single-rounded float32 monthly cent recovery.
    for annual_gross, childcare, expected in [
        (65_537.80, 42_342.41, 10.0),
        (65_536.16, 42_341.36, 0.0),
    ]:
        sim_hi = Simulation(
            tax_benefit_system=tbs,
            situation=_base_situation(wages=0, childcare=childcare),
        )
        sim_hi.set_input("tanf_gross_earned_income", 2026, [annual_gross, 0.0])
        assert sim_hi.calculate("al_tanf", "2026-01")[0] == pytest.approx(expected)


def test_tanf_gross_earned_income_preserves_ohio_and_arkansas_mixed_income():
    tbs = CountryTaxBenefitSystem()

    # Ohio applicant, Jan 2026, 2 people: $771.06 earned + $110.19 unearned = $881.25 limit.
    oh_sit = {
        "people": {
            "parent": {
                "age": {2026: 30},
                "tanf_gross_earned_income": {"2026-01": 771.06},
                "tanf_gross_unearned_income": {"2026-01": 110.19},
            },
            "child": {"age": {2026: 5}},
        },
        "spm_units": {"unit": {"members": ["parent", "child"]}},
        "households": {
            "hh": {"members": ["parent", "child"], "state_code": {2026: "OH"}}
        },
    }
    sim_oh = Simulation(tax_benefit_system=tbs, situation=oh_sit)
    assert (
        bool(sim_oh.calculate("oh_owf_initial_income_eligible", "2026-01")[0]) is True
    )
    assert sim_oh.calculate("oh_owf", "2026-01")[0] == pytest.approx(150.28, abs=0.05)

    # Ohio applicant, Jan 2026, 2 people via annual situation input:
    # $8,193.48/12 ($682.79) + $2,381.52/12 ($198.46) = $881.25 exact limit.
    # Preserving Core's default set_input_divide_by_period identity keeps
    # single-rounded float64->float32 division so the household stays eligible.
    oh_annual_sit = {
        "people": {
            "parent": {
                "age": {2026: 30},
                "tanf_gross_earned_income": {2026: 8_193.48},
                "tanf_gross_unearned_income": {2026: 2_381.52},
            },
            "child": {"age": {2026: 5}},
        },
        "spm_units": {"unit": {"members": ["parent", "child"]}},
        "households": {
            "hh": {"members": ["parent", "child"], "state_code": {2026: "OH"}}
        },
    }
    sim_oh_annual = Simulation(tax_benefit_system=tbs, situation=oh_annual_sit)
    assert (
        bool(sim_oh_annual.calculate("oh_owf_initial_income_eligible", "2026-01")[0])
        is True
    )

    # Arkansas recipient, Jan 2024, 3 people: $915.94 earned + $110.06 unearned = $1,026.
    ar_sit = {
        "people": {
            "parent": {
                "age": {2024: 30},
                "tanf_gross_earned_income": {"2024-01": 915.94},
                "tanf_gross_unearned_income": {"2024-01": 110.06},
            },
            "c1": {"age": {2024: 5}},
            "c2": {"age": {2024: 3}},
        },
        "spm_units": {
            "unit": {
                "members": ["parent", "c1", "c2"],
                "is_tanf_enrolled": {"2024-01": True},
            }
        },
        "households": {
            "hh": {"members": ["parent", "c1", "c2"], "state_code": {2024: "AR"}}
        },
    }
    sim_ar = Simulation(tax_benefit_system=tbs, situation=ar_sit)
    assert sim_ar.calculate("ar_tea", "2024-01")[0] == pytest.approx(102.0, abs=0.05)
