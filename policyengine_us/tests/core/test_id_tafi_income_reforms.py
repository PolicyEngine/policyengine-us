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


def test_id_tafi_warmed_branch_nonzero_january_and_partial_year_allocation():
    sim = Simulation(
        tax_benefit_system=CountryTaxBenefitSystem(),
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)

    # Nonzero January override changes warmed January from $309 -> $0 and
    # leaves $3,289 across 11 months ($299/mo -> $10/mo -> $110/yr).
    branch = sim.get_branch("partial_year")
    branch.set_input("tanf_gross_unearned_income", "2026-01", [299.99, 0.0])
    branch.set_input("tanf_gross_unearned_income", 2026, [2_799.99, 789.0])
    assert branch.calculate("id_tafi", "2026-01")[0] == pytest.approx(0.0)
    assert branch.calculate("id_tafi", 2026)[0] == pytest.approx(110.0)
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


def test_id_tafi_mixed_group_stock_parameter_and_work_incentive_reforms():
    # 1. Mixed person + group unearned sources preserve exact $10 grant.
    mixed_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["social_security", "snap"]
            }
        },
        country_id="us",
    )
    sit_m = _base_sit(wages=0, ss_parent=2_002, ss_child=386)
    sit_m["spm_units"]["unit"]["snap"] = {"2026-01": 50.0}
    sim_m = Simulation(
        tax_benefit_system=mixed_reform(CountryTaxBenefitSystem()),
        situation=sit_m,
    )
    assert sim_m.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)

    # 2. Annual STOCK variable is not divided by 12 ($309 - $120 = $189).
    stock_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["bank_account_assets"]
            }
        },
        country_id="us",
    )
    sit_s = _base_sit(wages=0, ss_parent=0, ss_child=0)
    sit_s["people"]["parent"]["bank_account_assets"] = {2026: 120.0}
    sim_s = Simulation(
        tax_benefit_system=stock_reform(CountryTaxBenefitSystem()),
        situation=sit_s,
    )
    assert sim_s.calculate("id_tafi", "2026-01")[0] == pytest.approx(189.0)

    # 3. Parameter path in sources list evaluates cleanly ($309 - 2*$10 = $289).
    param_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": [
                    "social_security",
                    "gov.states.id.tafi.minimum_payment",
                ]
            }
        },
        country_id="us",
    )
    sim_p = Simulation(
        tax_benefit_system=param_reform(CountryTaxBenefitSystem()),
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    assert sim_p.calculate("id_tafi", "2026-01")[0] == pytest.approx(289.0)

    # 4. Work-incentive reform with cents ($309.30) + $5,986 wages -> exact $10.
    wi_reform = Reform.from_dict(
        {
            "gov.states.id.tafi.work_incentive_table.amount.2": {
                "2026-01-01.2100-12-31": 309.30
            }
        },
        country_id="us",
    )
    sim_wi = Simulation(
        tax_benefit_system=wi_reform(CountryTaxBenefitSystem()),
        situation=_base_sit(wages=5_986, ss_parent=0, ss_child=0),
    )
    assert sim_wi.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)


def test_id_tafi_uprated_fractional_cents_do_not_round_up_via_float32():
    tbs = CountryTaxBenefitSystem()

    # $328.66 in 2025 wages uprates above $340 -> exact grant < $292 -> floors to $291.
    sit1 = {
        "people": {
            "parent": {
                "age": {2026: 30},
                "employment_income_before_lsr": {2025: 328.66},
            },
            "child": {"age": {2026: 10}},
        },
        "spm_units": {"unit": {"members": ["parent", "child"]}},
        "households": {
            "hh": {"members": ["parent", "child"], "state_code": {2026: "ID"}}
        },
    }
    sim1 = Simulation(tax_benefit_system=tbs, situation=sit1)
    assert sim1.calculate("id_tafi", "2026-01")[0] == pytest.approx(291.0)

    # $26.76 in 2025 wages + $3,571.39 in 2026 SS -> exact grant < $10 -> pays $0.
    sit2 = {
        "people": {
            "parent": {
                "age": {2026: 30},
                "employment_income_before_lsr": {2025: 26.76},
                "social_security": {2026: 3_571.39},
            },
            "child": {"age": {2026: 10}},
        },
        "spm_units": {"unit": {"members": ["parent", "child"]}},
        "households": {
            "hh": {"members": ["parent", "child"], "state_code": {2026: "ID"}}
        },
    }
    sim2 = Simulation(tax_benefit_system=tbs, situation=sit2)
    assert sim2.calculate("id_tafi", "2026-01")[0] == pytest.approx(0.0)
