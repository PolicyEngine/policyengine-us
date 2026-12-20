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


def test_id_tafi_r8_regressions():
    tbs = CountryTaxBenefitSystem()

    # 1. Partial-year allocation with accumulated float32 subtraction error
    # (11-month remainder: [310.99, 3278] minus Jan [299.99, 0] -> [1, 298]/mo -> $10/mo -> $110/yr)
    # and 1-month remainder (11 explicit months + annual total).
    sim1 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    assert sim1.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)
    b1 = sim1.get_branch("partial_year_sub_err")
    b1.set_input("tanf_gross_unearned_income", "2026-01", [299.99, 0.0])
    b1.set_input("tanf_gross_unearned_income", 2026, [310.99, 3_278.0])
    assert b1.calculate("id_tafi", "2026-01")[0] == pytest.approx(0.0)
    assert b1.calculate("id_tafi", 2026)[0] == pytest.approx(110.0)

    # 1-month remainder case: 11 months of [299.99, 0] + annual [3300.89, 298] -> Dec = [1, 298] -> $10 grant.
    b1b = sim1.get_branch("one_month_remainder")
    for m in range(1, 12):
        b1b.set_input("tanf_gross_unearned_income", f"2026-{m:02d}", [299.99, 0.0])
    b1b.set_input("tanf_gross_unearned_income", 2026, [3_300.89, 298.0])
    assert b1b.calculate("id_tafi", "2026-12")[0] == pytest.approx(10.0)

    # 2. All three explicit non-K12 school attendance flags exempt 17yo student wages.
    for flag in (
        "is_part_time_college_student",
        "four_year_college_student",
        "technical_institution_student",
    ):
        sit2 = {
            "people": {
                "parent": {"age": {2026: 40}},
                "teen": {
                    "age": {2026: 17},
                    "is_in_k12_school": {2026: False},
                    flag: {2026: True},
                    "employment_income_before_lsr": {2026: 2_400},
                },
            },
            "spm_units": {"unit": {"members": ["parent", "teen"]}},
            "households": {
                "hh": {"members": ["parent", "teen"], "state_code": {2026: "ID"}}
            },
        }
        sim2 = Simulation(tax_benefit_system=tbs, situation=sit2)
        assert sim2.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0), flag

    # 3. Divorced 17yo student loses dependent-child status per IDAPA 16.03.08.127
    # while sibling with default divorce_year=2010 remains exempt.
    sit3 = {
        "people": {
            "adult": {"age": {2026: 40}},
            "teen": {
                "age": {2026: 17},
                "is_in_k12_school": {2026: True},
                "divorce_year": {2026: 2025},
                "employment_income_before_lsr": {2026: 2_400},
            },
            "infant": {"age": {2026: 1}},
        },
        "spm_units": {"unit": {"members": ["adult", "teen", "infant"]}},
        "households": {
            "hh": {
                "members": ["adult", "teen", "infant"],
                "state_code": {2026: "ID"},
            }
        },
    }
    sim3 = Simulation(tax_benefit_system=tbs, situation=sit3)
    assert sim3.calculate("id_tafi", "2026-01")[0] == pytest.approx(269.0)

    # 4. Reformed unearned source with `subtracts` (tax_exempt_unemployment_compensation)
    # must not expand `adds` without applying `subtracts`.
    sub_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["tax_exempt_unemployment_compensation"]
            }
        },
        country_id="us",
    )
    sit4 = {
        "people": {
            "parent": {"age": {2026: 30}, "unemployment_compensation": {2026: 1_200}},
            "child": {"age": {2026: 10}},
        },
        "spm_units": {"unit": {"members": ["parent", "child"]}},
        "households": {
            "hh": {"members": ["parent", "child"], "state_code": {2026: "ID"}}
        },
    }
    sim4 = Simulation(
        tax_benefit_system=sub_reform(CountryTaxBenefitSystem()),
        situation=sit4,
    )
    assert sim4.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)

    # 5. Eligibility override on non-Idaho unit must not bypass StateCode.ID on grant.
    sit5 = {
        "people": {
            "p_id": {"age": {2026: 30}},
            "c_id": {"age": {2026: 10}},
            "p_wa": {"age": {2026: 30}},
            "c_wa": {"age": {2026: 10}},
        },
        "spm_units": {
            "u_id": {
                "members": ["p_id", "c_id"],
                "id_tafi_eligible": {"2026-01": True},
            },
            "u_wa": {
                "members": ["p_wa", "c_wa"],
                "id_tafi_eligible": {"2026-01": True},
            },
        },
        "households": {
            "hh_id": {"members": ["p_id", "c_id"], "state_code": {2026: "ID"}},
            "hh_wa": {"members": ["p_wa", "c_wa"], "state_code": {2026: "WA"}},
        },
    }
    sim5 = Simulation(tax_benefit_system=tbs, situation=sit5)
    assert sim5.calculate("id_tafi", "2026-01") == pytest.approx([309.0, 0.0])
