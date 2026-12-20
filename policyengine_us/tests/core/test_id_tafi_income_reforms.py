import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_core.variables import Variable

from policyengine_us.entities import Person
from policyengine_us.model_api import MONTH, USD
from policyengine_us.system import CountryTaxBenefitSystem


def _base_sit(wages=2_412, ss_parent=1_200, ss_child=0):
    return {
        "people": {
            "parent": {
                "age": {2026: 30},
                "employment_income_before_lsr": {2026: wages},
                "social_security": {2026: ss_parent},
            },
            "child": {
                "age": {2026: 10},
                "social_security": {2026: ss_child},
            },
        },
        "spm_units": {"unit": {"members": ["parent", "child"]}},
        "households": {
            "household": {
                "members": ["parent", "child"],
                "state_code": {2026: "ID"},
            }
        },
    }


def test_id_tafi_warmed_branch_partial_year_allocation_and_overrides():
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)

    branch = sim.get_branch("partial_year")
    branch.set_input("tanf_gross_unearned_income", "2026-01", [0.0, 0.0])
    branch.set_input("tanf_gross_unearned_income", 2026, [2_400.0, 889.0])
    assert branch.calculate("id_tafi", 2026)[0] == pytest.approx(419.0)
    assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)


def test_id_tafi_custom_float32_unearned_reform_preserves_ten_dollar_grant():
    class tanf_gross_unearned_income(Variable):
        value_type = float
        entity = Person
        label = "TANF gross unearned income"
        unit = USD
        definition_period = MONTH

        def formula(person, period, parameters):
            return person("social_security", period.this_year) / 12

    replace = type(
        "CustomUnearnedDiv12",
        (Reform,),
        {"apply": lambda self: self.replace_variable(tanf_gross_unearned_income)},
    )
    sim = Simulation(
        tax_benefit_system=replace(CountryTaxBenefitSystem()),
        situation=_base_sit(wages=0, ss_parent=3_081.60, ss_child=506.40),
    )
    assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)


def test_id_tafi_honors_group_variable_source_reform_and_abolitions():
    group_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["snap"]
            }
        },
        country_id="us",
    )
    sit = _base_sit(wages=0, ss_parent=0, ss_child=0)
    sit["spm_units"]["unit"]["snap"] = {"2026-01": 50.0}
    sim_g = Simulation(
        tax_benefit_system=group_reform(CountryTaxBenefitSystem()),
        situation=sit,
    )
    assert sim_g.calculate("id_tafi", "2026-01")[0] == pytest.approx(209.0)

    abol = Reform.from_dict(
        {"gov.abolitions.tanf_gross_earned_income": {"2026-01-01.2100-12-31": True}},
        country_id="us",
    )
    sim_a = Simulation(
        tax_benefit_system=abol(CountryTaxBenefitSystem()),
        situation=_base_sit(wages=2_412, ss_parent=1_200),
    )
    assert sim_a.calculate("id_tafi_grant_standard", "2026-01")[0] == pytest.approx(
        209.0
    )
