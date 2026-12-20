import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_core.variables import Variable

from policyengine_us.entities import Person
from policyengine_us.model_api import MONTH, USD
from policyengine_us.system import CountryTaxBenefitSystem


def _base_situation(wages=1_200, pension=0):
    return {
        "people": {
            "parent": {
                "age": {2026: 30},
                "employment_income_before_lsr": {2026: wages},
                "pension_income": {2026: pension},
            },
            "child": {"age": {2026: 5}},
        },
        "spm_units": {"unit": {"members": ["parent", "child"]}},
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
    for wages, pension in [(5_031.40, 12), (5_021.40, 19)]:
        sim = Simulation(
            tax_benefit_system=replace_reform(CountryTaxBenefitSystem()),
            situation=_base_situation(wages=wages, pension=pension),
        )
        assert sim.calculate("al_tanf", "2026-01")[0] == pytest.approx(10.0)
