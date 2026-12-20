import pytest
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation
from policyengine_core.variables import Variable

from policyengine_us.entities import Person
from policyengine_us.model_api import MONTH, USD
from policyengine_us.system import CountryTaxBenefitSystem

_BASE_TBS = None


def _get_base_tbs():
    global _BASE_TBS
    if _BASE_TBS is None:
        _BASE_TBS = CountryTaxBenefitSystem()
    return _BASE_TBS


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


def test_id_tafi_warmed_branch_partial_year_and_explicit_subminimum():
    tbs = _get_base_tbs()
    sim = Simulation(
        tax_benefit_system=tbs,
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)

    # 1. Nonzero January override changes warmed Jan $309 -> $0, leaving $10/mo -> $110/yr.
    branch = sim.get_branch("partial_year")
    branch.set_input("tanf_gross_unearned_income", "2026-01", [299.99, 0.0])
    branch.set_input("tanf_gross_unearned_income", 2026, [2_799.99, 789.0])
    assert branch.calculate("id_tafi", "2026-01")[0] == pytest.approx(0.0)
    assert branch.calculate("id_tafi", 2026)[0] == pytest.approx(110.0)
    assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)

    # 2. 6-month ($2,100.90 Jan-Jun + $14,399.40 annual -> $299/mo -> $60/yr)
    # and 11-month ($1,500.99 Jan-Nov + $16,809.89 annual -> $299 Dec -> $10) on warmed branches.
    b6 = sim.get_branch("six_month_alloc")
    for m in range(1, 7):
        b6.set_input("tanf_gross_unearned_income", f"2026-{m:02d}", [2_100.90, 0.0])
    b6.set_input("tanf_gross_unearned_income", 2026, [14_399.40, 0.0])
    assert b6.calculate("id_tafi", 2026)[0] == pytest.approx(60.0)

    b11 = sim.get_branch("eleven_month_alloc")
    for m in range(1, 12):
        b11.set_input("tanf_gross_unearned_income", f"2026-{m:02d}", [1_500.99, 0.0])
    b11.set_input("tanf_gross_unearned_income", 2026, [16_809.89, 0.0])
    assert b11.calculate("id_tafi", "2026-12")[0] == pytest.approx(10.0)

    # 3. Twelve explicit monthly id_tafi_grant_standard inputs with Dec=$9.9999
    # must NOT promote explicit subminimum $9.9999 to $10.
    b_sub = sim.get_branch("explicit_submin")
    for m in range(1, 12):
        b_sub.set_input("id_tafi_grant_standard", f"2026-{m:02d}", [309.0])
    b_sub.set_input("id_tafi_grant_standard", "2026-12", [9.9999])
    assert b_sub.calculate("id_tafi", "2026-12")[0] == pytest.approx(0.0)

    # 4. Direct grant-standard partial-year cent allocation (Jan $255.96 + annual $365.96
    # -> exact $10/mo across Feb-Dec -> $365.96/yr, no float64 subtraction residue).
    b_gs = sim.get_branch("grant_standard_partial")
    b_gs.set_input("id_tafi_grant_standard", "2026-01", [255.96])
    b_gs.set_input("id_tafi_grant_standard", 2026, [365.96])
    assert b_gs.calculate("id_tafi", 2026)[0] == pytest.approx(365.96)


def test_id_tafi_reforms_custom_group_stock_indexed_param_eternal_and_projected():
    base_tbs = _get_base_tbs()

    # 1. Custom float32 unearned reform preserves exact $10 grant.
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
    sim_c = Simulation(
        tax_benefit_system=replace(base_tbs.clone()),
        situation=_base_sit(wages=0, ss_parent=3_081.60, ss_child=506.40),
    )
    assert sim_c.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)

    # 2. Mixed person + SPM group unearned sources preserve exact $10 grant.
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
        tax_benefit_system=mixed_reform(base_tbs.clone()), situation=sit_m
    )
    assert sim_m.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)

    # 3. Annual STOCK variable is not divided by 12 ($309 - $120 = $189).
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
        tax_benefit_system=stock_reform(base_tbs.clone()), situation=sit_s
    )
    assert sim_s.calculate("id_tafi", "2026-01")[0] == pytest.approx(189.0)

    # 4. Indexed parameter path in sources list evaluates via Core's resolver ($269).
    param_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": [
                    "gov.states.id.dhw.iccp.copay.amount.size_2.full_time[0].amount",
                ]
            }
        },
        country_id="us",
    )
    sim_p = Simulation(
        tax_benefit_system=param_reform(base_tbs.clone()),
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    assert sim_p.calculate("id_tafi", "2026-01")[0] == pytest.approx(269.0)

    # 5. Eternal source variable (ss_calculator_monthly_amount) does not raise ValueError ($209).
    et_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["ss_calculator_monthly_amount"]
            }
        },
        country_id="us",
    )
    sit_et = _base_sit(wages=0, ss_parent=0, ss_child=0)
    sit_et["people"]["parent"]["ss_calculator_monthly_amount"] = {2026: 100.0}
    sit_et["people"]["child"]["ss_calculator_monthly_amount"] = {2026: 0.0}
    sim_et = Simulation(
        tax_benefit_system=et_reform(base_tbs.clone()), situation=sit_et
    )
    assert sim_et.calculate("id_tafi", "2026-01")[0] == pytest.approx(209.0)

    # 6. Projected annual tax-unit source (tax_unit_social_security) preserves $10 grant.
    tu_ann_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["tax_unit_social_security"]
            }
        },
        country_id="us",
    )
    sit_tua = _base_sit(wages=4_822, ss_parent=173.71, ss_child=173.69)
    sit_tua["tax_units"] = {"tu": {"members": ["parent", "child"]}}
    sim_tua = Simulation(
        tax_benefit_system=tu_ann_reform(base_tbs.clone()), situation=sit_tua
    )
    assert sim_tua.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)

    # 7. Projected monthly tax-unit source (slcsp) partial-year allocation preserves $110/yr.
    tu_mon_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["social_security", "slcsp"]
            }
        },
        country_id="us",
    )
    sit_tum = _base_sit(wages=0, ss_parent=2_002, ss_child=386)
    sit_tum["tax_units"] = {"tu": {"members": ["parent", "child"]}}
    sim_tum = Simulation(
        tax_benefit_system=tu_mon_reform(base_tbs.clone()), situation=sit_tum
    )
    sim_tum.set_input("slcsp", "2026-01", [512.04])
    sim_tum.set_input("slcsp", 2026, [1_062.04])
    assert sim_tum.calculate("id_tafi", 2026)[0] == pytest.approx(110.0)

    # 8. Work-incentive reform with cents ($309.30) + $5,986 wages -> exact $10.
    wi_reform = Reform.from_dict(
        {
            "gov.states.id.tafi.work_incentive_table.amount.2": {
                "2026-01-01.2100-12-31": 309.30
            }
        },
        country_id="us",
    )
    sim_wi = Simulation(
        tax_benefit_system=wi_reform(base_tbs.clone()),
        situation=_base_sit(wages=5_986, ss_parent=0, ss_child=0),
    )
    assert sim_wi.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)

    # 9. Source with `subtracts` (tax_exempt_unemployment_compensation) honors subtracts.
    sub_reform = Reform.from_dict(
        {
            "gov.hhs.tanf.cash.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["tax_exempt_unemployment_compensation"]
            }
        },
        country_id="us",
    )
    sit_sub = _base_sit(wages=0, ss_parent=0, ss_child=0)
    sit_sub["people"]["parent"]["unemployment_compensation"] = {2026: 1_200}
    sim_sub = Simulation(
        tax_benefit_system=sub_reform(base_tbs.clone()), situation=sit_sub
    )
    assert sim_sub.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)


def test_id_tafi_uprating_divorce_and_id_state_code_str():
    tbs = _get_base_tbs()

    # 1. Uprated fractional cents never round up via float32.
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
    assert Simulation(tax_benefit_system=tbs, situation=sit1).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(291.0)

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
    assert Simulation(tax_benefit_system=tbs, situation=sit2).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(0.0)

    # 2. Divorced 17yo loses exemption while 16yo student sibling earning $2,400
    # with default divorce_year=2010 remains exempt ($269).
    sit3 = {
        "people": {
            "adult": {"age": {2026: 40}},
            "teen": {
                "age": {2026: 17},
                "is_in_k12_school": {2026: True},
                "divorce_year": {2026: 2025},
                "employment_income_before_lsr": {2026: 2_400},
            },
            "sibling": {
                "age": {2026: 16},
                "is_in_k12_school": {2026: True},
                "employment_income_before_lsr": {2026: 2_400},
            },
        },
        "spm_units": {"unit": {"members": ["adult", "teen", "sibling"]}},
        "households": {
            "hh": {
                "members": ["adult", "teen", "sibling"],
                "state_code": {2026: "ID"},
            }
        },
    }
    assert Simulation(tax_benefit_system=tbs, situation=sit3).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(269.0)

    # 3. Warmed branch setting state_code_str="ID" matches Core's ID mask ($309),
    # while WA with id_tafi_eligible override still receives $0.
    sit_str = {
        "people": {"p": {"age": {2026: 30}}, "c": {"age": {2026: 10}}},
        "spm_units": {"u": {"members": ["p", "c"]}},
        "households": {"hh": {"members": ["p", "c"]}},
    }
    sim_str = Simulation(tax_benefit_system=tbs, situation=sit_str)
    _ = sim_str.calculate("id_tafi", "2026-01")
    b_id = sim_str.get_branch("id_str")
    b_id.set_input("state_code_str", 2026, ["ID"])
    assert b_id.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)

    sit_wa = {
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
    assert Simulation(tax_benefit_system=tbs, situation=sit_wa).calculate(
        "id_tafi", "2026-01"
    ) == pytest.approx([309.0, 0.0])
