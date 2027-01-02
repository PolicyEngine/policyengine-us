import gc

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
    _ = b6.calculate("id_tafi", "2026-07")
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

    # 4. Direct grant-standard partial-year cent allocation (Jan $255.96, warm Feb,
    # annual $365.96 -> exact $10/mo across Feb-Dec -> $365.96/yr).
    b_gs = sim.get_branch("grant_standard_partial")
    b_gs.set_input("id_tafi_grant_standard", "2026-01", [255.96])
    _ = b_gs.calculate("id_tafi", "2026-02")
    b_gs.set_input("id_tafi_grant_standard", 2026, [365.96])
    assert b_gs.calculate("id_tafi", 2026)[0] == pytest.approx(365.96)


def _run_reform_case(case_name):
    """Run one reform case in isolation and release its cloned system immediately."""
    base_tbs = _get_base_tbs()
    try:
        if case_name == "custom_div12":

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
                {
                    "apply": lambda self: self.replace_variable(
                        tanf_gross_unearned_income
                    )
                },
            )
            sim = Simulation(
                tax_benefit_system=replace(base_tbs.clone()),
                situation=_base_sit(wages=0, ss_parent=3_081.60, ss_child=506.40),
            )
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)
        elif case_name == "mixed_group":
            reform = Reform.from_dict(
                {
                    "gov.hhs.tanf.cash.income.sources.unearned": {
                        "2026-01-01.2100-12-31": ["social_security", "snap"]
                    }
                },
                country_id="us",
            )
            sit = _base_sit(wages=0, ss_parent=2_002, ss_child=386)
            sit["spm_units"]["unit"]["snap"] = {"2026-01": 50.0}
            sim = Simulation(tax_benefit_system=reform(base_tbs.clone()), situation=sit)
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)
        elif case_name == "stock":
            reform = Reform.from_dict(
                {
                    "gov.hhs.tanf.cash.income.sources.unearned": {
                        "2026-01-01.2100-12-31": ["bank_account_assets"]
                    }
                },
                country_id="us",
            )
            sit = _base_sit(wages=0, ss_parent=0, ss_child=0)
            sit["people"]["parent"]["bank_account_assets"] = {2026: 120.0}
            sim = Simulation(tax_benefit_system=reform(base_tbs.clone()), situation=sit)
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(189.0)
        elif case_name == "indexed_param":
            reform = Reform.from_dict(
                {
                    "gov.hhs.tanf.cash.income.sources.unearned": {
                        "2026-01-01.2100-12-31": [
                            "gov.states.id.dhw.iccp.copay.amount.size_2.full_time[0].amount",
                        ]
                    }
                },
                country_id="us",
            )
            sim = Simulation(
                tax_benefit_system=reform(base_tbs.clone()),
                situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
            )
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(269.0)
        elif case_name == "eternal_source":
            reform = Reform.from_dict(
                {
                    "gov.hhs.tanf.cash.income.sources.unearned": {
                        "2026-01-01.2100-12-31": ["ss_calculator_monthly_amount"]
                    }
                },
                country_id="us",
            )
            sit = _base_sit(wages=0, ss_parent=0, ss_child=0)
            sit["people"]["parent"]["ss_calculator_monthly_amount"] = {2026: 173.71}
            sit["people"]["child"]["ss_calculator_monthly_amount"] = {2026: 125.29}
            sim = Simulation(tax_benefit_system=reform(base_tbs.clone()), situation=sit)
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)
        elif case_name == "projected_annual":
            reform = Reform.from_dict(
                {
                    "gov.hhs.tanf.cash.income.sources.unearned": {
                        "2026-01-01.2100-12-31": ["tax_unit_social_security"]
                    }
                },
                country_id="us",
            )
            sit = _base_sit(wages=4_822, ss_parent=173.71, ss_child=173.69)
            sit["tax_units"] = {"tu": {"members": ["parent", "child"]}}
            sim = Simulation(tax_benefit_system=reform(base_tbs.clone()), situation=sit)
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)
        elif case_name == "projected_monthly":
            reform = Reform.from_dict(
                {
                    "gov.hhs.tanf.cash.income.sources.unearned": {
                        "2026-01-01.2100-12-31": ["social_security", "slcsp"]
                    }
                },
                country_id="us",
            )
            sit = _base_sit(wages=0, ss_parent=2_002, ss_child=386)
            sit["tax_units"] = {"tu": {"members": ["parent", "child"]}}
            sim = Simulation(tax_benefit_system=reform(base_tbs.clone()), situation=sit)
            sim.set_input("slcsp", "2026-01", [512.04])
            sim.set_input("slcsp", 2026, [1_062.04])
            assert sim.calculate("id_tafi", 2026)[0] == pytest.approx(110.0)
        elif case_name == "work_incentive_cents":
            reform = Reform.from_dict(
                {
                    "gov.states.id.tafi.work_incentive_table.amount.2": {
                        "2026-01-01.2100-12-31": 309.30
                    }
                },
                country_id="us",
            )
            sim = Simulation(
                tax_benefit_system=reform(base_tbs.clone()),
                situation=_base_sit(wages=5_986, ss_parent=0, ss_child=0),
            )
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)
        elif case_name == "subtracts":
            reform = Reform.from_dict(
                {
                    "gov.hhs.tanf.cash.income.sources.unearned": {
                        "2026-01-01.2100-12-31": [
                            "tax_exempt_unemployment_compensation"
                        ]
                    }
                },
                country_id="us",
            )
            sit = _base_sit(wages=0, ss_parent=0, ss_child=0)
            sit["people"]["parent"]["unemployment_compensation"] = {2026: 1_200}
            sim = Simulation(tax_benefit_system=reform(base_tbs.clone()), situation=sit)
            assert sim.calculate("id_tafi", "2026-01")[0] == pytest.approx(309.0)
    finally:
        gc.collect()


@pytest.mark.parametrize(
    "case_name",
    [
        "custom_div12",
        "mixed_group",
        "stock",
        "indexed_param",
        "eternal_source",
        "projected_annual",
        "projected_monthly",
        "work_incentive_cents",
        "subtracts",
    ],
)
def test_id_tafi_reforms_isolated(case_name):
    _run_reform_case(case_name)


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


def test_id_tafi_r11_precision_and_status_regressions():
    """Verify delete_arrays + date selector, stored branch values,
    situation precision, multi-year/fractional-cent allocations, zero-net
    cancellation, high-income annual exactness, unmarried minor parent student,
    and disabled-veteran surviving spouse status."""
    tbs = _get_base_tbs()

    # 1. Deleting February after $365.96 allocation and setting date selector
    #    to $9.9999 on February 1 pays $0 because $9.9999 is below $10.
    sim1 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    sim1.set_input("id_tafi_grant_standard", "2026-01", [255.96])
    sim1.set_input("id_tafi_grant_standard", 2026, [365.96])
    sim1.delete_arrays("id_tafi_grant_standard", "2026-02")
    sim1.set_input("id_tafi_grant_standard", "2026-02-01", [9.9999])
    assert sim1.calculate("id_tafi", "2026-02")[0] == pytest.approx(0.0)

    # 2. Both branch entries store as $10 in float32. Section 254 pays $10.
    # The next possible grant below it is $10 - $1/6,000, about $9.99983.
    sim2 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    b2 = sim2.get_branch("prec_collision")
    b2.set_input("id_tafi_grant_standard", "2026-01", [9.9999996])
    assert b2.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)
    b2.set_input("id_tafi_grant_standard", "2026-01", [10.0])
    assert b2.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)

    # 3. The situation also stores $9.9999996 as $10, payable under section 254.
    # With annual cents the next lower grant is $10 - $1/6,000, about $9.99983.
    sit3 = _base_sit(wages=0, ss_parent=0, ss_child=0)
    sit3["spm_units"]["unit"]["id_tafi_grant_standard"] = {"2026-01": 9.9999996}
    assert Simulation(tax_benefit_system=tbs, situation=sit3).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(10.0)

    # 4. Multi-year allocation (year:2026:2) leaving $10/mo pays $410.14 in 2026.
    sim4 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    sim4.set_input("id_tafi_grant_standard", "2026-01", [300.14])
    sim4.set_input("id_tafi_grant_standard", "year:2026:2", [530.14])
    assert sim4.calculate("id_tafi", 2026)[0] == pytest.approx(410.14)

    # 5. Fractional-cent allocation ($150.001 Jan + $260.001 annual -> $10/mo -> $260.001/yr).
    sim5 = Simulation(
        tax_benefit_system=tbs,
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    sim5.set_input("id_tafi_grant_standard", "2026-01", [150.001])
    sim5.set_input("id_tafi_grant_standard", 2026, [260.001])
    assert sim5.calculate("id_tafi", 2026)[0] == pytest.approx(260.001)

    # 6. Zero net earnings ($100k + $90,000.02 wages vs -$95,000.01 x 2 SE loss)
    #    with $2,400 SS does not activate work incentive ($109, not $189).
    sit6 = {
        "people": {
            "a1": {
                "age": {2026: 35},
                "employment_income_before_lsr": {2026: 100_000.0},
                "self_employment_income_before_lsr": {2026: -95_000.01},
                "social_security": {2026: 2_400.0},
            },
            "a2": {
                "age": {2026: 35},
                "employment_income_before_lsr": {2026: 90_000.02},
                "self_employment_income_before_lsr": {2026: -95_000.01},
            },
            "c": {"age": {2026: 5}},
        },
        "spm_units": {"u": {"members": ["a1", "a2", "c"]}},
        "households": {
            "hh": {"members": ["a1", "a2", "c"], "state_code": {2026: "ID"}}
        },
    }
    assert Simulation(tax_benefit_system=tbs, situation=sit6).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(109.0)

    # 7. Annual income above unique-cent threshold ($135,000.01 wages - $129,020.01 SE
    #    loss = $5,980 exact net earnings -> $10 minimum grant).
    sit7 = _base_sit(wages=135_000.01, ss_parent=0, ss_child=0)
    sit7["people"]["parent"]["self_employment_income_before_lsr"] = {2026: -129_020.01}
    assert Simulation(tax_benefit_system=tbs, situation=sit7).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(10.0)

    # 8. Unmarried 17yo student parent living with 40yo household-head parent keeps
    #    student earnings exemption per IDAPA §§127-128 & §215.03 ($309).
    sit8 = {
        "people": {
            "grandparent": {
                "age": {2026: 40},
                "person_id": {2026: 1},
                "is_household_head": {2026: True},
            },
            "minor_student": {
                "age": {2026: 17},
                "person_id": {2026: 2},
                "parent_1_id": {2026: 1},
                "is_in_k12_school": {2026: True},
                "employment_income_before_lsr": {2026: 2_400},
            },
            "infant": {
                "age": {2026: 1},
                "person_id": {2026: 3},
                "parent_1_id": {2026: 2},
            },
        },
        "spm_units": {"u": {"members": ["grandparent", "minor_student", "infant"]}},
        "households": {
            "hh": {
                "members": ["grandparent", "minor_student", "infant"],
                "state_code": {2026: "ID"},
            }
        },
    }
    assert Simulation(tax_benefit_system=tbs, situation=sit8).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(309.0)

    # 9. Disabled-veteran surviving spouse status disqualifies widowed minor ($189).
    sit9 = {
        "people": {
            "adult": {"age": {2026: 40}},
            "widowed_minor": {
                "age": {2026: 17},
                "is_in_k12_school": {2026: True},
                "is_surviving_spouse_of_disabled_veteran": {2026: True},
                "employment_income_before_lsr": {2026: 2_400},
            },
        },
        "spm_units": {"u": {"members": ["adult", "widowed_minor"]}},
        "households": {
            "hh": {"members": ["adult", "widowed_minor"], "state_code": {2026: "ID"}}
        },
    }
    assert Simulation(tax_benefit_system=tbs, situation=sit9).calculate(
        "id_tafi", "2026-01"
    )[0] == pytest.approx(189.0)


def test_id_tafi_branch_crosses_minimum_payment():
    sim = Simulation(
        tax_benefit_system=_get_base_tbs(),
        situation=_base_sit(wages=0, ss_parent=0, ss_child=0),
    )
    branch = sim.get_branch("minimum_payment")
    branch.set_input("id_tafi_grant_standard", "2026-01", [9.9999])
    assert branch.calculate("id_tafi", "2026-01")[0] == pytest.approx(0.0)
    branch.set_input("id_tafi_grant_standard", "2026-01", [10.0])
    assert branch.calculate("id_tafi", "2026-01")[0] == pytest.approx(10.0)
