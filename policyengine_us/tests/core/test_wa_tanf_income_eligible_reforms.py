import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_core.variables import Variable

from policyengine_us.entities import Person
from policyengine_us.model_api import MONTH, USD
from policyengine_us.system import CountryTaxBenefitSystem


def _split_earnings_situation(parent_wages=9_600.60, minor_wages=467.40):
    return {
        "people": {
            "parent": {
                "age": {2018: 35},
                "employment_income_before_lsr": {2018: parent_wages},
            },
            "minor": {
                "age": {2018: 17},
                "is_in_secondary_school": {2018: False},
                "is_full_time_student": {2018: False},
                "employment_income_before_lsr": {2018: minor_wages},
            },
        },
        "spm_units": {"unit": {"members": ["parent", "minor"]}},
        "households": {
            "household": {
                "members": ["parent", "minor"],
                "state_code": {2018: "WA"},
            }
        },
    }


def test_wa_tanf_income_eligible_warmed_branch_and_parent_isolation():
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation=_split_earnings_situation(6_000.0, 0.0),
    )
    assert bool(sim.calculate("wa_tanf_income_eligible", "2018-01")[0]) is True

    branch = sim.get_branch("over_limit")
    branch.set_input("tanf_gross_earned_income", "2018-01", [900.0, 0.0])
    assert bool(branch.calculate("wa_tanf_income_eligible", "2018-01")[0]) is False
    assert bool(sim.calculate("wa_tanf_income_eligible", "2018-01")[0]) is True


def test_wa_tanf_income_eligible_honors_abolition_and_neutralization():
    abolish = Reform.from_dict(
        {"gov.abolitions.tanf_gross_earned_income": {"2018-01-01.2100-12-31": True}},
        country_id="us",
    )
    sim_a = Simulation(
        tax_benefit_system=abolish(CountryTaxBenefitSystem()),
        situation=_split_earnings_situation(9_600.60, 467.40),
    )
    assert bool(sim_a.calculate("wa_tanf_income_eligible", "2018-01")[0]) is True

    neutralize = type(
        "NeutralizeTanfGrossEarned",
        (Reform,),
        {"apply": lambda self: self.neutralize_variable("tanf_gross_earned_income")},
    )
    sim_n = Simulation(
        tax_benefit_system=neutralize(CountryTaxBenefitSystem()),
        situation=_split_earnings_situation(9_600.60, 467.40),
    )
    assert bool(sim_n.calculate("wa_tanf_income_eligible", "2018-01")[0]) is True


@pytest.mark.parametrize(
    ("parent_wages", "minor_wages"),
    [
        (9_600.60, 467.40),
        (9_601.56, 466.44),
    ],
)
def test_wa_tanf_income_eligible_wage_only_reform_preserves_cutoff_precision(
    parent_wages, minor_wages
):
    class tanf_gross_earned_income(Variable):
        value_type = float
        entity = Person
        label = "TANF gross earned income"
        unit = USD
        definition_period = MONTH
        adds = ["employment_income_before_lsr"]

    replace = type(
        "WageOnlyTanfGrossEarned",
        (Reform,),
        {"apply": lambda self: self.replace_variable(tanf_gross_earned_income)},
    )
    sim = Simulation(
        tax_benefit_system=replace(CountryTaxBenefitSystem()),
        situation=_split_earnings_situation(parent_wages, minor_wages),
    )
    assert bool(sim.calculate("wa_tanf_income_eligible", "2018-01")[0]) is False


def test_wa_tanf_income_eligible_partial_year_override_preserves_cutoff_precision():
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation=_split_earnings_situation(0.0, 0.0),
    )
    sim.set_input("tanf_gross_earned_income", "2018-01", [800.0, 39.0])
    sim.set_input("tanf_gross_earned_income", "2018", [9_600.05, 467.95])
    assert bool(sim.calculate("wa_tanf_income_eligible", "2018-01")[0]) is False
    assert bool(sim.calculate("wa_tanf_income_eligible", "2018-02")[0]) is False
    assert float(sim.calculate("wa_tanf", "2018-02")[0]) == 0.0
