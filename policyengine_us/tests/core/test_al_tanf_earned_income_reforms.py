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

    # Annual overrides preserve pre-float32 float64 precision across high-dollar
    # collisions ($98,311.40 vs $98,311.39 and $98,304.31) while keeping Core's
    # native set_input_divide_by_period identity.
    for annual_gross, childcare, expected in [
        (65_537.80, 42_342.41, 10.0),
        (65_536.16, 42_341.36, 0.0),
        (98_311.40, 65_284.00, 10.0),
        (98_311.39, 65_284.00, 0.0),
        (98_304.31, 65_278.99, 0.0),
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


def test_al_tanf_partial_year_override_and_multisource_reforms():
    # 1. Partial-year monthly + annual tanf_gross_earned_income override keeps
    # exact float64 remaining-month share ($5,503.85 / 11 = $500.35 -> $150.11 -> $10).
    tbs = CountryTaxBenefitSystem()
    sim_py = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=0, childcare=668.94),
    )
    sim_py.set_input("tanf_gross_earned_income", "2026-01", [2_048.11, 0.0])
    sim_py.set_input("tanf_gross_earned_income", 2026, [7_551.96, 0.0])
    assert sim_py.calculate("al_tanf", "2026-02")[0] == pytest.approx(10.0)

    # 2. Custom reform that intentionally rounds combined monthly wages + SE to
    # cents must keep its rounded $8,192.25 ($10 grant), not revert to unrounded sum.
    def _make_rounded_reform():
        class tanf_gross_earned_income(Variable):
            value_type = float
            entity = Person
            label = "TANF gross earned income"
            unit = USD
            definition_period = MONTH

            def formula(person, period, parameters):
                return np.round(
                    person("employment_income_before_lsr", period)
                    + person("self_employment_income_before_lsr", period),
                    2,
                )

        return type(
            "RoundedMultiSource",
            (Reform,),
            {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
        )

    rounded_reform = _make_rounded_reform()
    sit_round = _base_situation(wages=50_000.13, childcare=65_280.90)
    sit_round["people"]["parent"]["self_employment_income_before_lsr"] = {
        2026: 48_306.86
    }
    sim_round = Simulation(
        tax_benefit_system=rounded_reform(CountryTaxBenefitSystem()),
        situation=sit_round,
    )
    assert sim_round.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)

    # 3. Custom reform that plainly sums monthly wages + SE matches actual
    # monthly source arrays and preserves exact float64 sum ($10 grant).
    def _make_sum_reform():
        class tanf_gross_earned_income(Variable):
            value_type = float
            entity = Person
            label = "TANF gross earned income"
            unit = USD
            definition_period = MONTH

            def formula(person, period, parameters):
                return person("employment_income_before_lsr", period) + person(
                    "self_employment_income_before_lsr", period
                )

        return type(
            "PlainMultiSourceSum",
            (Reform,),
            {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
        )

    sum_reform = _make_sum_reform()
    sit_sum = _base_situation(wages=4_531.30, pension=12)
    sit_sum["people"]["parent"]["self_employment_income_before_lsr"] = {2026: 500.10}
    sim_sum = Simulation(
        tax_benefit_system=sum_reform(CountryTaxBenefitSystem()),
        situation=sit_sum,
    )
    assert sim_sum.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)


def test_al_tanf_r12_precision_isolation_and_reforms():
    tbs = CountryTaxBenefitSystem()

    # 1. Annual branch override does not inherit parent precision ($98,311.40 -> $98,311.39).
    sim1 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=0, childcare=65_284.00),
    )
    sim1.set_input("tanf_gross_earned_income", 2026, [98_311.40, 0.0])
    assert sim1.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)
    br1 = sim1.get_branch("override_lower")
    br1.set_input("tanf_gross_earned_income", 2026, [98_311.39, 0.0])
    assert br1.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)
    assert sim1.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)

    # 2. Cloned simulation mutation does not alter original simulation's precision sidecar.
    sim2 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=0, childcare=65_284.00),
    )
    sim2.set_input("tanf_gross_earned_income", 2026, [98_311.40, 0.0])
    clone2 = sim2.clone()
    clone2.delete_arrays("tanf_gross_earned_income")
    clone2.set_input("tanf_gross_earned_income", 2026, [98_311.39, 0.0])
    assert clone2.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)
    assert sim2.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)

    # 3. 9-month partial-year allocation ($2,048.11 Jan-Sep, $19,934.04 annual -> $500.35 Dec)
    # preserves $10 grant and validates per-person without affecting a second household.
    sit3 = {
        "people": {
            "p1": {"age": {2026: 30}},
            "c1": {"age": {2026: 5}},
            "p2": {"age": {2026: 30}},
            "c2": {"age": {2026: 5}},
        },
        "spm_units": {
            "u1": {"members": ["p1", "c1"], "childcare_expenses": {2026: 668.94}},
            "u2": {"members": ["p2", "c2"], "childcare_expenses": {2026: 65_284.00}},
        },
        "households": {
            "h1": {"members": ["p1", "c1"], "state_code": {2026: "AL"}},
            "h2": {"members": ["p2", "c2"], "state_code": {2026: "AL"}},
        },
    }
    sim3 = Simulation(tax_benefit_system=tbs, situation=sit3)
    for m in range(1, 10):
        sim3.set_input(
            "tanf_gross_earned_income", f"2026-{m:02d}", [2_048.11, 0.0, 0.0, 0.0]
        )
    sim3.set_input("tanf_gross_earned_income", 2026, [19_934.04, 0.0, 24_577.85, 0.0])
    assert list(sim3.calculate("al_tanf", "2026-12")) == pytest.approx([10.0, 10.0])

    sim3_alt = Simulation(tax_benefit_system=tbs, situation=sit3)
    for m in range(1, 10):
        sim3_alt.set_input(
            "tanf_gross_earned_income", f"2026-{m:02d}", [0.0, 0.0, 0.0, 0.0]
        )
    sim3_alt.set_input("tanf_gross_earned_income", 2026, [0.0, 0.0, 24_577.85, 0.0])
    assert sim3_alt.calculate("al_tanf", "2026-12")[1] == pytest.approx(10.0)

    # 4. Plain-sum and wage-only reforms colliding with exact float32 cents still
    # match baseline ($0 for $50,000.03 + $48,306.96; and $98,304.59 wages).
    def _make_sum_reform():
        class tanf_gross_earned_income(Variable):
            value_type = float
            entity = Person
            label = "TANF gross earned income"
            unit = USD
            definition_period = MONTH

            def formula(person, period, parameters):
                return person("employment_income_before_lsr", period) + person(
                    "self_employment_income_before_lsr", period
                )

        return type(
            "PlainSumCollision",
            (Reform,),
            {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
        )

    sit4 = _base_situation(wages=50_000.03, childcare=65_280.90)
    sit4["people"]["parent"]["self_employment_income_before_lsr"] = {2026: 48_306.96}
    sim4_base = Simulation(tax_benefit_system=tbs, situation=sit4)
    sim4_ref = Simulation(
        tax_benefit_system=_make_sum_reform()(CountryTaxBenefitSystem()),
        situation=sit4,
    )
    assert sim4_base.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)
    assert sim4_ref.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)

    def _make_wage_only_reform():
        class tanf_gross_earned_income(Variable):
            value_type = float
            entity = Person
            label = "TANF gross earned income"
            unit = USD
            definition_period = MONTH

            def formula(person, period, parameters):
                return person("employment_income_before_lsr", period)

        return type(
            "WageOnlyCollision",
            (Reform,),
            {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
        )

    sit4b = _base_situation(wages=98_304.59, childcare=65_279.22)
    sim4b_base = Simulation(tax_benefit_system=tbs, situation=sit4b)
    sim4b_ref = Simulation(
        tax_benefit_system=_make_wage_only_reform()(CountryTaxBenefitSystem()),
        situation=sit4b,
    )
    assert sim4b_base.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)
    assert sim4b_ref.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)

    # 5. 11-month partial-year countable income ($294.499697) is not prematurely rounded to $294.50.
    sim5 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=0, childcare=668.96),
    )
    sim5.set_input("tanf_gross_earned_income", "2026-01", [2_048.11, 0.0])
    sim5.set_input("tanf_gross_earned_income", 2026, [7_551.92, 0.0])
    assert sim5.calculate("al_tanf", "2026-02")[0] == pytest.approx(10.0)

    # 6. Scalar input on single-person pregnant unit preserves precision ($10).
    sit6 = {
        "people": {"p": {"age": {2026: 25}, "is_pregnant": {2026: True}}},
        "spm_units": {"u": {"members": ["p"], "childcare_expenses": {2026: 1_148.94}}},
        "households": {"h": {"members": ["p"], "state_code": {2026: "AL"}}},
    }
    sim6 = Simulation(tax_benefit_system=tbs, situation=sit6)
    sim6.set_input("tanf_gross_earned_income", "2026-01", 2_048.11)
    sim6.set_input("tanf_gross_earned_income", 2026, 7_551.96)
    assert sim6.calculate("al_tanf", "2026-02")[0] == pytest.approx(10.0)


def test_al_tanf_r13_boundary_isolation_partial_overrides_and_reform_forms():
    """Verify R13/R14 edge cases: exact half-dollar budgets, per-person unearned
    isolation, direct partial-year countable/unearned overrides, float32 scalar
    inputs, 2-arg and add() reform formulas, and branch.get_holder().set_input."""
    tbs = CountryTaxBenefitSystem()

    # 1. Exact half-dollar budget ($6,170 wages + $785 childcare -> $294.50 -> $0).
    sim1 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=6_170, childcare=785),
    )
    assert sim1.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)

    # 2. Changing another household's unearned income never alters eligibility.
    sit2 = {
        "people": {
            "p1": {"age": {2026: 30}},
            "c1": {"age": {2026: 5}},
            "p2": {"age": {2026: 30}},
            "c2": {"age": {2026: 5}},
        },
        "spm_units": {
            "u1": {"members": ["p1", "c1"]},
            "u2": {"members": ["p2", "c2"]},
        },
        "households": {
            "h1": {"members": ["p1", "c1"], "state_code": {2026: "AL"}},
            "h2": {"members": ["p2", "c2"], "state_code": {2026: "AL"}},
        },
    }
    sim2a = Simulation(tax_benefit_system=tbs, situation=sit2)
    sim2a.set_input("tanf_gross_earned_income", "2026-01", [340.03, 0.0, 0.0, 0.0])
    sim2a.set_input("tanf_gross_unearned_income", "2026-01", [56.48, 0.0, 256.09, 0.0])
    assert list(sim2a.calculate("al_tanf", "2026-01")) == pytest.approx([0.0, 48.0])

    sim2b = Simulation(tax_benefit_system=tbs, situation=sit2)
    sim2b.set_input("tanf_gross_earned_income", "2026-01", [340.03, 0.0, 0.0, 0.0])
    sim2b.set_input(
        "tanf_gross_unearned_income", "2026-01", [56.48, 0.0, 256.09, 38.41]
    )
    assert list(sim2b.calculate("al_tanf", "2026-01")) == pytest.approx([0.0, 0.0])

    # 3. Direct partial-year overrides leaving exact $294.50 pay $0 for all 3 vars.
    for var_name, is_person in [
        ("al_tanf_countable_income", False),
        ("al_tanf_countable_earned_income", False),
        ("tanf_gross_unearned_income", True),
    ]:
        sim3 = Simulation(tax_benefit_system=tbs, situation=_base_situation(wages=0))
        jan_val = [4_096.22, 0.0] if is_person else [4_096.22]
        yr_val = [7_335.72, 0.0] if is_person else [7_335.72]
        sim3.set_input(var_name, "2026-01", jan_val)
        sim3.set_input(var_name, 2026, yr_val)
        assert sim3.calculate("al_tanf", "2026-02")[0] == pytest.approx(0.0)

    # 4. Float32 scalar input matches singleton float32 array ($10).
    sit4 = {
        "people": {"p": {"age": {2026: 25}, "is_pregnant": {2026: True}}},
        "spm_units": {"u": {"members": ["p"], "childcare_expenses": {2026: 466.02}}},
        "households": {"h": {"members": ["p"], "state_code": {2026: "AL"}}},
    }
    sim4 = Simulation(tax_benefit_system=tbs, situation=sit4)
    sim4.set_input("tanf_gross_earned_income", "2026-01", np.float32(419.05))
    assert sim4.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)

    # 5. 2-arg formula reform preserves precision ($0).
    def _make_two_arg_reform():
        class tanf_gross_earned_income(Variable):
            value_type = float
            entity = Person
            label = "TANF gross earned income"
            unit = USD
            definition_period = MONTH

            def formula(person, period):
                return person("employment_income_before_lsr", period)

        return type(
            "TwoArgWageReform",
            (Reform,),
            {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
        )

    sim5 = Simulation(
        tax_benefit_system=_make_two_arg_reform()(tbs.clone()),
        situation=_base_situation(wages=98_304.59, childcare=65_279.22),
    )
    assert sim5.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)

    # 6. Reform formula using Core add() preserves precision ($0).
    from policyengine_us.model_api import add

    def _make_add_reform():
        class tanf_gross_earned_income(Variable):
            value_type = float
            entity = Person
            label = "TANF gross earned income"
            unit = USD
            definition_period = MONTH

            def formula(person, period, parameters):
                return add(
                    person,
                    period,
                    [
                        "employment_income_before_lsr",
                        "self_employment_income_before_lsr",
                    ],
                )

        return type(
            "AddHelperReform",
            (Reform,),
            {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
        )

    sit6 = _base_situation(wages=50_000.03, childcare=65_280.90)
    sit6["people"]["parent"]["self_employment_income_before_lsr"] = {2026: 48_306.96}
    sim6 = Simulation(
        tax_benefit_system=_make_add_reform()(tbs.clone()),
        situation=sit6,
    )
    assert sim6.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)

    # 7. Direct branch.get_holder().set_input() records precision under default branch ($10).
    sim7 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=0, childcare=65_284.00),
    )
    b7 = sim7.get_branch("holder_direct")
    b7.get_holder("tanf_gross_earned_income").set_input(2026, [98_311.40, 0.0])
    assert b7.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)


def test_al_tanf_r15_precision_edge_cases():
    """Verify split aggregates, cache-vs-input, December partial-year, branch collision,
    mixed dtypes, multi-year overrides, DIVIDE options, and unearned reforms."""
    from policyengine_us.model_api import DIVIDE, add

    tbs = _base_tbs()

    # 1. Split annual interest income ($2,899.88 taxable + $100.13 exempt + $533.99 pension
    #    = $3,534.00/yr = $294.50/mo) pays $0, matching direct $3,000.01 interest_income.
    sit1 = _base_situation(wages=0, pension=533.99)
    sit1["people"]["parent"]["taxable_interest_income"] = {2026: 2_899.88}
    sit1["people"]["parent"]["tax_exempt_interest_income"] = {2026: 100.13}
    sim1 = Simulation(tax_benefit_system=tbs, situation=sit1)
    assert sim1.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)

    # 2. Calculating February before setting annual income does not mistake cached
    #    calculation for a supplied monthly input.
    sim2 = Simulation(tax_benefit_system=tbs, situation=_base_situation(wages=0))
    sim2.set_input("al_tanf_countable_income", "2026-01", [4_096.22])
    _ = sim2.calculate("al_tanf", "2026-02")
    sim2.set_input("al_tanf_countable_income", 2026, [7_335.72])
    assert sim2.calculate("al_tanf", "2026-02")[0] == pytest.approx(0.0)
    assert sim2.calculate("al_tanf", "2026-03")[0] == pytest.approx(0.0)

    # 3. 11 monthly inputs ($2,048.12 x 11) + $22,823.82 annual leaves exact $294.50
    #    in December for both gross unearned and countable earned overrides ($0).
    for var_name, is_person in [
        ("tanf_gross_unearned_income", True),
        ("al_tanf_countable_earned_income", False),
    ]:
        sim3 = Simulation(tax_benefit_system=tbs, situation=_base_situation(wages=0))
        m_val = [2_048.12, 0.0] if is_person else [2_048.12]
        yr_val = [22_823.82, 0.0] if is_person else [22_823.82]
        for month in range(1, 12):
            sim3.set_input(var_name, f"2026-{month:02d}", m_val)
        sim3.set_input(var_name, 2026, yr_val)
        assert sim3.calculate("al_tanf", "2026-12")[0] == pytest.approx(0.0)

    # 4. Branch override with float32-colliding exact value invalidates cached grant ($10).
    sim4 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_situation(wages=0, childcare=65_281.74),
    )
    sim4.set_input("tanf_gross_earned_income", 2026, [98_308.19, 0.0])
    assert sim4.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)
    b4 = sim4.get_branch("collision_override")
    b4.set_input(
        "tanf_gross_earned_income",
        "2026-01",
        np.array([8_192.35, 0.0], dtype=np.float32),
    )
    assert b4.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)

    # 5. Mixed numeric types [np.float32(419.05), 0.0] match [np.float32(419.05), np.float32(0)].
    sit5 = {
        "people": {
            "p1": {"age": {2026: 25}, "is_pregnant": {2026: True}},
            "p2": {"age": {2026: 25}, "is_pregnant": {2026: True}},
        },
        "spm_units": {
            "u1": {"members": ["p1"], "childcare_expenses": {2026: 466.02}},
            "u2": {"members": ["p2"]},
        },
        "households": {
            "h1": {"members": ["p1"], "state_code": {2026: "AL"}},
            "h2": {"members": ["p2"], "state_code": {2026: "AL"}},
        },
    }
    sim5 = Simulation(tax_benefit_system=tbs, situation=sit5)
    sim5.set_input("tanf_gross_earned_income", "2026-01", [np.float32(419.05), 0.0])
    assert list(sim5.calculate("al_tanf", "2026-01")) == pytest.approx([10.0, 264.0])

    # 6. Multi-year override (year:2026:2) preserves exact $294.50 across remaining months ($0).
    sim6 = Simulation(tax_benefit_system=tbs, situation=_base_situation(wages=0))
    sim6.set_input("al_tanf_countable_income", "2026-01", [8_192.11])
    sim6.set_input("al_tanf_countable_income", "year:2026:2", [14_965.61])
    assert sim6.calculate("al_tanf", "2026-02")[0] == pytest.approx(0.0)

    # 7. Explicit options=[DIVIDE] and options=[] in wage reforms preserve precision ($10).
    for opts in ([DIVIDE], []):

        def _make_opt_reform(opt_list=opts):
            class tanf_gross_earned_income(Variable):
                value_type = float
                entity = Person
                label = "TANF gross earned income"
                unit = USD
                definition_period = MONTH

                def formula(person, period):
                    return person(
                        "employment_income_before_lsr", period, options=opt_list
                    )

            return type(
                "OptWageReform",
                (Reform,),
                {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
            )

        sit7 = _base_situation(wages=5_031.40, pension=12.0)
        sim7 = Simulation(
            tax_benefit_system=_make_opt_reform()(tbs.clone()),
            situation=sit7,
        )
        assert sim7.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)

    # 8. Equivalent unearned-income reform using add() preserves precision ($0).
    def _make_unearned_add_reform():
        class tanf_gross_unearned_income(Variable):
            value_type = float
            entity = Person
            label = "TANF gross unearned income"
            unit = USD
            definition_period = MONTH

            def formula(person, period, parameters):
                return add(person, period, ["pension_income", "interest_income"])

        return type(
            "UnearnedAddReform",
            (Reform,),
            {"apply": lambda self: self.replace_variable(tanf_gross_unearned_income)},
        )

    sit8 = _base_situation(wages=0, pension=3_433.91)
    sit8["people"]["parent"]["taxable_interest_income"] = {2026: 100.09}
    sim8 = Simulation(
        tax_benefit_system=_make_unearned_add_reform()(tbs.clone()),
        situation=sit8,
    )
    assert sim8.calculate("al_tanf", "2026-01")[0] == pytest.approx(0.0)
