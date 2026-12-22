"""New York's itemizing election never costs more State plus City tax.

``ny_itemizes`` compares, in two branches, only the New York State and New
York City tax the election can move. This checks the choice against the
whole of ``ny_income_tax + nyc_income_tax``: for drawn households, the
model's choice leaves that tax no more than a cent above the other choice's,
calculated in a Simulation of its own with ``ny_itemizes`` set as an input.
YAML cannot draw households or set an input from another simulation's result.
"""

import numpy as np
import pytest

pytest.importorskip("hypothesis")

from hypothesis import (  # noqa: E402
    HealthCheck,
    Phase,
    assume,
    given,
    settings,
    strategies as st,
)
from policyengine_core.reforms import Reform  # noqa: E402

from policyengine_us import Simulation  # noqa: E402

YEARS = (2018, 2021, 2024)
TOLERANCE = 0.01


@st.composite
def household(draw):
    return {
        "year": draw(st.sampled_from(YEARS)),
        "nyc": draw(st.booleans()),
        "joint": draw(st.booleans()),
        "wages": draw(st.integers(20_000, 400_000)),
        "tuition": draw(st.sampled_from([0, 2_000, 5_000, 10_000])),
        "property_tax": draw(st.integers(0, 20_000)),
        "child": draw(st.booleans()),
    }


def build_situation(households, year, itemizes=None):
    people, tax_units, marital_units, households_ = {}, {}, {}, {}
    for i, case in enumerate(households):
        head = f"head_{i}"
        members = [head]
        people[head] = {
            "age": {year: 40},
            "employment_income": {year: case["wages"]},
            "qualified_tuition_expenses": {year: case["tuition"]},
            "real_estate_taxes": {year: case["property_tax"]},
        }
        marital_units[f"marital_unit_{i}"] = {"members": [head]}
        if case["joint"]:
            spouse = f"spouse_{i}"
            people[spouse] = {"age": {year: 40}}
            members.append(spouse)
            marital_units[f"marital_unit_{i}"]["members"].append(spouse)
        if case["child"]:
            child = f"child_{i}"
            people[child] = {"age": {year: 5}}
            members.append(child)
            marital_units[f"child_marital_unit_{i}"] = {"members": [child]}
        tax_units[f"tax_unit_{i}"] = {"members": members}
        if itemizes is not None:
            tax_units[f"tax_unit_{i}"]["ny_itemizes"] = {year: bool(itemizes[i])}
        households_[f"household_{i}"] = {
            "members": members,
            "state_code": {year: "NY"},
            "in_nyc": {year: case["nyc"]},
        }
    return {
        "people": people,
        "tax_units": tax_units,
        "marital_units": marital_units,
        "households": households_,
    }


def state_and_city_tax(simulation, year):
    return simulation.calculate("ny_income_tax", year) + simulation.calculate(
        "nyc_income_tax", year
    )


# Each year builds two Simulations, whose time hardly depends on the number
# of households, so one example draws them all.
@settings(
    max_examples=1,
    deadline=None,
    derandomize=True,
    database=None,
    # Hypothesis reports a failing draw unshrunk, since shrinking would
    # rebuild the Simulations at every step.
    phases=[Phase.generate],
    suppress_health_check=[
        HealthCheck.too_slow,
        HealthCheck.data_too_large,
        HealthCheck.filter_too_much,
    ],
)
@given(households=st.lists(household(), min_size=36, max_size=36))
def test_ny_itemizing_election_costs_no_more_state_and_city_tax(households):
    # Hypothesis first tries the simplest draw, 36 copies of one household.
    assume(len({tuple(case.items()) for case in households}) > 1)
    for year in YEARS:
        cases = [case for case in households if case["year"] == year]
        if not cases:
            continue
        model = Simulation(situation=build_situation(cases, year))
        itemizes = model.calculate("ny_itemizes", year)
        tax = state_and_city_tax(model, year)
        other = Simulation(situation=build_situation(cases, year, ~itemizes))
        other_tax = state_and_city_tax(other, year)
        for case, chosen, mine, theirs in zip(cases, itemizes, tax, other_tax):
            assert mine <= theirs + TOLERANCE, (case, bool(chosen), mine, theirs)


def test_set_input_explicit_zero_spouse_agi_matches_situation():
    """Explicit zero overrides via ``Simulation.set_input`` match situation inputs."""
    base = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "charitable_cash_donations": {"2025": 12_200},
            },
            "b": {
                "age": {"2025": 38},
                "employment_income": {"2025": 8_500},
                "charitable_cash_donations": {"2025": 2_000},
            },
        },
        "tax_units": {
            "a_return": {"members": ["a"], "filing_status": {"2025": "SEPARATE"}},
            "b_return": {"members": ["b"], "filing_status": {"2025": "SEPARATE"}},
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {"home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}},
    }
    sit_explicit = {
        **base,
        "tax_units": {
            "a_return": {
                **base["tax_units"]["a_return"],
                "spouse_separate_adjusted_gross_income": {"2025": 8_500},
            },
            "b_return": {
                **base["tax_units"]["b_return"],
                "spouse_separate_adjusted_gross_income": {"2025": 0},
            },
        },
    }
    sim_sit = Simulation(situation=sit_explicit)
    sim_set = Simulation(situation=base)
    sim_set.set_input("spouse_separate_adjusted_gross_income", 2025, [8_500, 0])
    assert (
        sim_set.calculate("ny_itemizes", 2025).tolist()
        == sim_sit.calculate("ny_itemizes", 2025).tolist()
    )
    assert float(sim_set.calculate("ny_income_tax", 2025).sum()) == float(
        sim_sit.calculate("ny_income_tax", 2025).sum()
    )
    assert abs(float(sim_set.calculate("ny_income_tax", 2025).sum()) - 2_136.50) < 0.01


def test_branch_explicit_zero_override_invalidates_cached_ny_tax():
    """Calling set_input with an explicit zero on a calculated branch recomputes tax."""
    sit = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "charitable_cash_donations": {"2025": 12_200},
            },
            "b": {
                "age": {"2025": 38},
                "employment_income": {"2025": 8_500},
                "charitable_cash_donations": {"2025": 2_000},
            },
        },
        "tax_units": {
            "a_return": {
                "members": ["a"],
                "filing_status": {"2025": "SEPARATE"},
                "spouse_separate_adjusted_gross_income": {"2025": 8_500},
            },
            "b_return": {
                "members": ["b"],
                "filing_status": {"2025": "SEPARATE"},
            },
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {"home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}},
    }
    sim = Simulation(situation=sit)
    assert abs(float(sim.calculate("ny_income_tax", 2025).sum()) - 2_165.0) < 0.01
    branch = sim.get_branch("explicit_zero_override")
    branch.set_input("spouse_separate_adjusted_gross_income", 2025, [8_500, 0])
    assert abs(float(branch.calculate("ny_income_tax", 2025).sum()) - 2_136.50) < 0.01
    assert abs(float(sim.calculate("ny_income_tax", 2025).sum()) - 2_165.0) < 0.01


def test_mutating_caller_situation_dict_and_preexisting_not_itemizing_branch():
    """Caller dict mutation and pre-existing ny_not_itemizing branch stay isolated."""
    sit = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "deductible_mortgage_interest": {"2025": 16_000},
            },
            "b": {
                "age": {"2025": 38},
                "claimable_as_dependent_on_another_return": {"2025": True},
                "aca_advance_ptc_paid_on_eligible_estimate": {"2025": True},
            },
        },
        "tax_units": {
            "a_return": {
                "members": ["a"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": True},
            },
            "b_return": {
                "members": ["b"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": False},
                "ny_tax_unit_is_required_to_file": {"2025": True},
            },
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {"home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}},
    }
    sim = Simulation(situation=sit)
    # Mutating caller's situation dict after construction must not alter sim.
    sit["tax_units"]["a_return"]["ny_tax_unit_is_required_to_file"] = {"2025": True}
    # Pre-existing ny_not_itemizing branch must keep its supplied inputs intact.
    existing = sim.get_branch("ny_not_itemizing")
    existing.set_input("ny_tax_unit_is_required_to_file", 2025, [False, True])
    assert sim.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        True,
    ]
    assert abs(float(sim.calculate("ny_income_tax", 2025).sum()) - 2_145.0) < 0.01
    assert sim.branches["ny_not_itemizing"] is existing
    assert existing.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        False,
        True,
    ]


def test_r9_ny_nyc_order_aliases_nonresident_branch_equality_and_2017_joint():
    """Verify all 6 R9 P1 regressions for NY itemization and filing coordination."""
    # P1 #1: NYC spouses with partial filing override produce identical $3,500.25
    # combined tax regardless of whether filing obligation is queried first.
    nyc_sit = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "deductible_mortgage_interest": {"2025": 16_000},
            },
            "b": {
                "age": {"2025": 38},
                "claimable_as_dependent_on_another_return": {"2025": True},
                "aca_advance_ptc_paid_on_eligible_estimate": {"2025": True},
            },
        },
        "tax_units": {
            "a_return": {
                "members": ["a"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": True},
            },
            "b_return": {
                "members": ["b"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": False},
                "ny_tax_unit_is_required_to_file": {"2025": True},
            },
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {
            "home": {
                "members": ["a", "b"],
                "state_code": {"2025": "NY"},
                "in_nyc": {"2025": True},
            }
        },
    }
    sim_order1 = Simulation(situation=nyc_sit)
    assert sim_order1.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        True,
    ]
    comb1 = float(
        sim_order1.calculate("ny_income_tax", 2025).sum()
        + sim_order1.calculate("nyc_income_tax", 2025).sum()
    )
    sim_order2 = Simulation(situation=nyc_sit)
    comb2 = float(
        sim_order2.calculate("ny_income_tax", 2025).sum()
        + sim_order2.calculate("nyc_income_tax", 2025).sum()
    )
    assert abs(comb1 - 3_500.25) < 0.01
    assert abs(comb2 - 3_500.25) < 0.01

    # P1 #2: Annual input aliases ("2025-01", "month:2025-01:12") preserve partial
    # filing override ($2,145) and explicit zero spouse-AGI overrides.
    for alias in ("2025-01", "month:2025-01:12"):
        sit_alias = {
            "people": nyc_sit["people"],
            "tax_units": {
                "a_return": {
                    "members": ["a"],
                    "filing_status": {"2025": "SEPARATE"},
                    "ny_itemizes": {"2025": True},
                },
                "b_return": {
                    "members": ["b"],
                    "filing_status": {"2025": "SEPARATE"},
                    "ny_itemizes": {"2025": False},
                    "ny_tax_unit_is_required_to_file": {alias: True},
                },
            },
            "marital_units": nyc_sit["marital_units"],
            "households": {
                "home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}
            },
        }
        sim_a = Simulation(situation=sit_alias)
        assert abs(float(sim_a.calculate("ny_income_tax", 2025).sum()) - 2_145.0) < 0.01

    # P1 #4: Calculating on a branch named ``ny_itemizing`` stays isolated ($2,165).
    sit_br = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "charitable_cash_donations": {"2025": 12_200},
            },
            "b": {
                "age": {"2025": 38},
                "employment_income": {"2025": 8_500},
                "charitable_cash_donations": {"2025": 2_000},
            },
        },
        "tax_units": {
            "a_return": {
                "members": ["a"],
                "filing_status": {"2025": "SEPARATE"},
                "spouse_separate_adjusted_gross_income": {"2025": 8_500},
            },
            "b_return": {"members": ["b"], "filing_status": {"2025": "SEPARATE"}},
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {"home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}},
    }
    sim_br = Simulation(situation=sit_br)
    br = sim_br.get_branch("ny_itemizing")
    assert br.calculate("ny_itemizes", 2025).tolist() == [False, False]
    assert br.calculate("ny_itemized_election_applies", 2025).tolist() == [False, False]
    assert abs(float(br.calculate("ny_income_tax", 2025).sum()) - 2_165.0) < 0.01


def test_r10_ny_filing_override_abolition_reform_and_holder_isolation():
    """R10 regressions: ignored/deleted overrides, abolition, 2-arg reform, holder branch collision."""
    from policyengine_core.reforms import Reform

    partial_sit = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "deductible_mortgage_interest": {"2025": 16_000},
            },
            "b": {
                "age": {"2025": 38},
                "claimable_as_dependent_on_another_return": {"2025": True},
                "aca_advance_ptc_paid_on_eligible_estimate": {"2025": True},
            },
        },
        "tax_units": {
            "a_return": {
                "members": ["a"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": True},
            },
            "b_return": {
                "members": ["b"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": False},
                "ny_tax_unit_is_required_to_file": {"2025": True},
            },
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {"home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}},
    }

    # P1 #2a: Ignored "2025-01" runtime write does not suppress computed filing obligation.
    sim_ign = Simulation(situation=partial_sit)
    sim_ign.set_input("ny_tax_unit_is_required_to_file", "2025-01", [True, True])
    assert sim_ign.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        True,
    ]
    assert abs(float(sim_ign.calculate("ny_income_tax", 2025).sum()) - 2_145.0) < 0.01

    # P1 #2b: Deleting branch 2025 override originally supplied via month:2024-01:24.
    sim_del = Simulation(situation=partial_sit)
    br_del = sim_del.get_branch("br_del")
    br_del.set_input(
        "ny_tax_unit_is_required_to_file", "month:2024-01:24", [False, True]
    )
    br_del.delete_arrays("ny_tax_unit_is_required_to_file", 2025)
    br_del.drop_computed_arrays()
    assert br_del.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        True,
    ]
    assert abs(float(br_del.calculate("ny_income_tax", 2025).sum()) - 2_145.0) < 0.01

    # P1 #5: Partial filing override honors gov.abolitions.ny_tax_unit_is_required_to_file.
    ab_reform = Reform.from_dict(
        {
            "gov.abolitions.ny_tax_unit_is_required_to_file": {
                "2025-01-01.2025-12-31": True
            }
        },
        country_id="us",
    )
    sit_ab = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "deductible_mortgage_interest": {"2025": 16_000},
            },
            "b": {"age": {"2025": 38}, "employment_income": {"2025": 50_000}},
            "c": {"age": {"2025": 40}, "employment_income": {"2025": 50_000}},
        },
        "tax_units": {
            "a_return": {
                "members": ["a"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": True},
            },
            "b_return": {
                "members": ["b"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": False},
            },
            "c_return": {
                "members": ["c"],
                "ny_tax_unit_is_required_to_file": {"2025": False},
            },
        },
        "marital_units": {
            "couple": {"members": ["a", "b"]},
            "single_c": {"members": ["c"]},
        },
        "households": {
            "home": {"members": ["a", "b"], "state_code": {"2025": "NY"}},
            "home_c": {"members": ["c"], "state_code": {"2025": "NY"}},
        },
    }
    sim_ab = Simulation(situation=sit_ab, reform=ab_reform)
    assert sim_ab.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        False,
        False,
        False,
    ]
    assert (
        abs(float(sim_ab.calculate("ny_income_tax", 2025)[:2].sum()) - 3_850.0) < 0.01
    )

    # P1 #6: Two-argument reform formula works under partial filing overrides.
    from policyengine_core.variables import Variable

    class TwoArgReqReform(Reform):
        def apply(self):
            class ny_tax_unit_is_required_to_file(Variable):
                def formula(tax_unit, period):
                    return tax_unit("tax_unit_is_required_to_file", period)

            self.update_variable(ny_tax_unit_is_required_to_file)

    sim_2arg = Simulation(situation=partial_sit, reform=TwoArgReqReform)
    assert sim_2arg.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        True,
    ]

    # P1 #7: Caller-supplied holder input under unregistered __ny_coord_not_itemizing.
    sit_col = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "deductible_mortgage_interest": {"2025": 16_000},
            },
            "b": {"age": {"2025": 38}, "employment_income": {"2025": 50_000}},
        },
        "tax_units": {
            "a_return": {
                "members": ["a"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": True},
            },
            "b_return": {
                "members": ["b"],
                "filing_status": {"2025": "SEPARATE"},
                "ny_itemizes": {"2025": False},
            },
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {"home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}},
    }
    sim_col = Simulation(situation=sit_col)
    sim_col.get_holder("ny_tax_unit_is_required_to_file").set_input(
        2025, [False, True], branch_name="__ny_coord_not_itemizing"
    )
    assert abs(float(sim_col.calculate("ny_income_tax", 2025).sum()) - 4_290.0) < 0.01


def test_r11_ny_itemizes_and_federal_sfi_regressions():
    """Cover all 10 R11 P1 fixes: mixed aliases on elections & axes, runtime
    filing overrides, 1-cell axes, multiyear spouse AGI remainder & strings,
    numeric-indicator reforms, abolished spouse inputs, 2017 IRC 63(c)(6)(A)
    federal/NY consistency & mixed-state spouses, and Yonkers surcharge."""
    import numpy as np
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    # P1 #1: Mixed annual aliases on ny_elects_tuition_credit_when_itemizing
    s1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 16_000},
                    "qualified_tuition_expenses": {2025: 2_000},
                },
                "b": {
                    "age": {2025: 38},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 16_000},
                    "qualified_tuition_expenses": {2025: 2_000},
                },
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
            "marital_units": {"m": {"members": ["a", "b"]}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "b": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "ny_elects_tuition_credit_when_itemizing": {"2025-01": True},
                },
            },
        }
    )
    assert abs(float(s1.calculate("ny_income_tax", 2025).sum()) - 3_010.0) < 0.01

    base_partial = {
        "people": {
            "a": {
                "age": {2025: 40},
                "employment_income": {2025: 50_000},
                "deductible_mortgage_interest": {2025: 16_000},
            },
            "b": {"age": {2025: 38}, "employment_income": {2025: 50_000}},
        },
        "households": {"h": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
        "marital_units": {"m": {"members": ["a", "b"]}},
        "tax_units": {
            "a": {
                "members": ["a"],
                "filing_status": {2025: "SEPARATE"},
                "ny_itemizes": {2025: True},
            },
            "b": {
                "members": ["b"],
                "filing_status": {2025: "SEPARATE"},
                "ny_itemizes": {2025: False},
                "ny_tax_unit_is_required_to_file": {2025: True},
            },
        },
    }

    # P1 #2: Active runtime filing overrides (direct holder & multiyear branch)
    s2 = Simulation(situation=base_partial)
    s2.get_holder("ny_tax_unit_is_required_to_file").set_input(2025, [False, True])
    assert s2.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        False,
        True,
    ]
    assert abs(float(s2.calculate("ny_income_tax", 2025).sum()) - 3_850.0) < 0.01

    s2b = Simulation(situation=base_partial)
    br2 = s2b.get_branch("ov")
    br2.set_input("ny_tax_unit_is_required_to_file", "month:2024-01:24", [False, True])
    assert br2.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        False,
        True,
    ]
    assert abs(float(br2.calculate("ny_income_tax", 2025).sum()) - 3_850.0) < 0.01

    # P1 #3: Single-cell axis preserves computed filing obligation
    sit3 = dict(base_partial)
    sit3["axes"] = [
        [
            {
                "name": "employment_income",
                "min": 50_000,
                "max": 50_000,
                "count": 1,
                "period": 2025,
                "index": 0,
            }
        ]
    ]
    s3 = Simulation(situation=sit3)
    assert s3.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        True,
    ]
    assert abs(float(s3.calculate("ny_income_tax", 2025).sum()) - 4_290.0) < 0.01

    # P1 #4: Mixed annual aliases supplied through axes
    sit4 = dict(base_partial)
    sit4["axes"] = [
        [
            {
                "name": "ny_tax_unit_is_required_to_file",
                "min": 1,
                "max": 1,
                "count": 2,
                "period": "2025-01",
                "index": 0,
            }
        ]
    ]
    s4 = Simulation(situation=sit4)
    t4 = s4.calculate("ny_income_tax", 2025)
    assert abs(float(t4[:2].sum()) - 4_290.0) < 0.01
    assert abs(float(t4[2:].sum()) - 4_290.0) < 0.01

    # P1 #5: Multiyear spouse income remainder allocation and numeric strings
    s5 = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 5_000}},
                "b": {"age": {2025: 38}, "employment_income": {2025: 5_000}},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
            "marital_units": {"m": {"members": ["a", "b"]}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "spouse_separate_adjusted_gross_income": {
                        "2024-01": 5_000,
                        "month:2024-01:24": 30_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "spouse_separate_adjusted_gross_income": {
                        "month:2024-01:24": "30000"
                    },
                },
            },
        }
    )
    assert np.allclose(
        s5.calculate("spouse_separate_adjusted_gross_income", 2025),
        [25_000.0, 15_000.0],
    )

    # P1 #6: Reform returning float indicators casts cleanly under partial overrides
    class FloatReqReform(Reform):
        def apply(self):
            class ny_tax_unit_is_required_to_file(Variable):
                def formula(tax_unit, period):
                    return tax_unit("tax_unit_is_required_to_file", period).astype(
                        float
                    )

            self.update_variable(ny_tax_unit_is_required_to_file)

    s6 = Simulation(reform=FloatReqReform, situation=base_partial)
    assert abs(float(s6.calculate("ny_income_tax", 2025).sum()) - 4_290.0) < 0.01

    # P1 #7: Abolished spouse_separate_adjusted_gross_income stays zeroed
    ab_sagi = Reform.from_dict(
        {
            "gov.abolitions.spouse_separate_adjusted_gross_income": {
                "2025-01-01.2100-12-31": True
            }
        },
        country_id="us",
    )
    s7_ov = Simulation(
        reform=ab_sagi,
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 38}, "employment_income": {2025: 10_000}},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
            "marital_units": {"m": {"members": ["a", "b"]}},
            "tax_units": {
                "a": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "b": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "spouse_separate_adjusted_gross_income": {2025: 0},
                },
            },
        },
    )
    s7_no = Simulation(
        reform=ab_sagi,
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 38}, "employment_income": {2025: 10_000}},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
            "marital_units": {"m": {"members": ["a", "b"]}},
            "tax_units": {
                "a": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "b": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
        },
    )
    assert np.allclose(
        s7_ov.calculate("ny_household_credit_potential", 2025),
        s7_no.calculate("ny_household_credit_potential", 2025),
    )

    # R13: Caller-created branches named "itemizing"/"not_itemizing" keep own elections
    for bname in ("itemizing", "not_itemizing", "control"):
        s_br = Simulation(
            situation={
                "people": {
                    "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                    "b": {"age": {2025: 38}, "employment_income": {2025: 50_000}},
                },
                "marital_units": {"m": {"members": ["a", "b"]}},
                "tax_units": {
                    "a": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                    "b": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
                },
                "households": {
                    "h": {"members": ["a", "b"], "state_code": {2025: "TX"}}
                },
            }
        )
        br = s_br.get_branch(bname)
        br.set_input("tax_unit_itemizes", 2025, [True, True])
        assert br.calculate("standard_deduction", 2025).tolist() == [0.0, 0.0]
        _ = br.calculate("tax_liability_if_not_itemizing", 2025)
        assert br.calculate("tax_unit_itemizes", 2025).tolist() == [True, True]
        assert br.calculate("standard_deduction", 2025).tolist() == [0.0, 0.0]

    # R14: Retrieving parent's itemizing branch and resetting elections clears stale marker
    s_stale = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "a": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "b": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "TX"}}},
        }
    )
    _ = s_stale.calculate("tax_liability_if_itemizing", 2025)
    br_it = s_stale.get_branch("itemizing")
    br_it.set_input("tax_unit_itemizes", 2025, [False, False])
    br_it.set_input("separate_filer_itemizes", 2025, [False, False])
    assert np.allclose(
        br_it.calculate("income_tax", 2025), [3_871.50, 3_871.50], atol=0.05
    )

    # R14: Unlinked separate filer respects auto_carry_over_input_variables=False
    s_no_co = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "t": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2024: True},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    s_no_co.tax_benefit_system.auto_carry_over_input_variables = False
    try:
        assert s_no_co.calculate("separate_filer_itemizes", 2025).tolist() == [False]
    finally:
        s_no_co.tax_benefit_system.auto_carry_over_input_variables = True

    # R13: Abolished ny_yonkers_income_tax excluded from NY objective (requires Reform)
    sit_yonk_auto = {
        "people": {
            "a": {
                "age": {2025: 40},
                "employment_income": {2025: 50_000},
                "deductible_mortgage_interest": {2025: 15_500},
            },
            "b": {"age": {2025: 38}, "employment_income": {2025: 50_000}},
        },
        "households": {
            "ha": {
                "members": ["a"],
                "state_code": {2025: "NY"},
                "in_yonkers": {2025: True},
            },
            "hb": {"members": ["b"], "state_code": {2025: "NY"}},
        },
        "marital_units": {"m": {"members": ["a", "b"]}},
        "tax_units": {
            "a": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
            "b": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
        },
    }
    ab_yonk = Reform.from_dict(
        {"gov.abolitions.ny_yonkers_income_tax": {"2025-01-01.2100-12-31": True}},
        country_id="us",
    )
    s_ab_yonk = Simulation(situation=sit_yonk_auto, reform=ab_yonk)
    assert s_ab_yonk.calculate("ny_itemizes", 2025).tolist() == [False, False]
    assert abs(float(s_ab_yonk.calculate("ny_income_tax", 2025).sum()) - 4_290.0) < 0.05

    # R14: Multiyear axis remainder allocation, canonical key order, and Core validation
    from policyengine_core.errors import SituationParsingError

    s_ax_rem = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}}},
            "tax_units": {
                "t": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "spouse_separate_adjusted_gross_income": {"2024-01": 5_000},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "NY"}}},
            "axes": [
                [
                    {
                        "name": "spouse_separate_adjusted_gross_income",
                        "index": 0,
                        "count": 1,
                        "min": 30_000,
                        "max": 30_000,
                        "period": "month:2024-01:24",
                    }
                ]
            ],
        }
    )
    assert s_ax_rem.calculate(
        "spouse_separate_adjusted_gross_income", 2024
    ).tolist() == [5_000.0]
    assert s_ax_rem.calculate(
        "spouse_separate_adjusted_gross_income", 2025
    ).tolist() == [25_000.0]

    for bad_tu in (
        {"ny_itemizes": {"2025-01": "foo", 2025: False}},
        {
            "spouse_separate_adjusted_gross_income": {
                "2024-01": 5_000,
                "2025-01": 5_000,
                "month:2024-01:24": 30_000,
            }
        },
    ):
        with pytest.raises(SituationParsingError):
            Simulation(
                situation={
                    "people": {"a": {"age": {2025: 40}}},
                    "tax_units": {
                        "t": {
                            "members": ["a"],
                            "filing_status": {2025: "SEPARATE"},
                            **bad_tu,
                        }
                    },
                    "households": {"h": {"members": ["a"], "state_code": {2025: "NY"}}},
                }
            )

    # R13: Multiyear axis on ny_tax_unit_is_required_to_file preserves annual overrides
    s_my_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 16_000},
                },
                "b": {
                    "age": {2025: 38},
                    "claimable_as_dependent_on_another_return": {2025: True},
                    "aca_advance_ptc_paid_on_eligible_estimate": {2025: True},
                },
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "ny_itemizes": {2025: True},
                },
                "b": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "ny_itemizes": {2025: False},
                    "ny_tax_unit_is_required_to_file": {2025: True},
                },
            },
            "marital_units": {"m": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
            "axes": [
                [
                    {
                        "name": "ny_tax_unit_is_required_to_file",
                        "count": 2,
                        "min": 1,
                        "max": 1,
                        "index": 0,
                        "period": "month:2024-01:24",
                    }
                ]
            ],
        }
    )
    assert s_my_ax.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        True,
        True,
        True,
    ]
    assert abs(float(s_my_ax.calculate("ny_income_tax", 2025)[0]) - 2_145.0) < 0.05

    # R13: Axis targeting auto-created singleton tax unit preserves other unit's formula
    s_auto_ax = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {"a": {"members": ["a"]}},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
            "axes": [
                [
                    {
                        "name": "ny_tax_unit_is_required_to_file",
                        "count": 1,
                        "min": 0,
                        "max": 0,
                        "index": 1,
                        "period": "2025",
                    }
                ]
            ],
        }
    )
    assert s_auto_ax.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        False,
    ]

    # R13: Overlapping input normalization matches Core carry-forward & overwrite semantics
    s_ov1 = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "spouse_separate_tax_unit_size": {
                        "2024-01": 1,
                        "month:2024-01:24": 3,
                    },
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "NY"}}},
        }
    )
    assert int(s_ov1.calculate("spouse_separate_tax_unit_size", 2025)[0]) == 1

    s_ov2 = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {
                        "2024-01": False,
                        "month:2024-01:24": True,
                    },
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "NY"}}},
        }
    )
    assert (
        bool(s_ov2.calculate("ny_elects_tuition_credit_when_itemizing", 2025)[0])
        is False
    )

    s_ov3 = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "spouse_separate_adjusted_gross_income": {
                        "2025-01": 5_000,
                        "month:2025-01:12": 30_000,
                    },
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "NY"}}},
        }
    )
    assert (
        abs(
            float(s_ov3.calculate("spouse_separate_adjusted_gross_income", 2025)[0])
            - 30_000.0
        )
        < 0.01
    )

    s_ov4 = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {
                        "2025-01": True,
                        "2025": None,
                    },
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "NY"}}},
        }
    )
    assert (
        bool(s_ov4.calculate("ny_elects_tuition_credit_when_itemizing", 2025)[0])
        is True
    )

    # R13: Invalid non-Jan-1 year period start date is rejected by Core
    from policyengine_core.errors import SituationParsingError

    with pytest.raises(SituationParsingError):
        Simulation(
            situation={
                "people": {
                    "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}
                },
                "tax_units": {
                    "a": {"members": ["a"], "ny_itemizes": {"year:2025-01-03": True}}
                },
                "households": {"h": {"members": ["a"], "state_code": {2025: "NY"}}},
            }
        )


def test_r15_rebuild_scratch_stale_marker_abolition_caller_branch_and_axis_masks():
    """R15 regressions: rebuild seeding/validation, stale marker, abolition, caller branch, axes."""
    import numpy as np
    from policyengine_core.errors import SituationParsingError
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.tools.period_branch import get_override_branch

    # Rebuild preserves existing annual inputs and enforces conflicting-total validation.
    s_reb = Simulation(
        situation={
            "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000},
                },
                "tu_b": {
                    "members": ["b"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000},
                },
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
            },
        }
    )
    SimulationBuilder().build_from_entities(
        s_reb.tax_benefit_system,
        {
            "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "spouse_separate_adjusted_gross_income": {
                        "month:2024-01:24": 30_000
                    },
                },
                "tu_b": {
                    "members": ["b"],
                    "spouse_separate_adjusted_gross_income": {
                        "month:2024-01:24": 30_000,
                        2026: 6_000,
                    },
                },
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
            },
        },
        simulation=s_reb,
    )
    assert np.allclose(
        s_reb.calculate("spouse_separate_adjusted_gross_income", 2024), [5_000, 5_000]
    )
    assert np.allclose(
        s_reb.calculate("spouse_separate_adjusted_gross_income", 2025), [25_000, 25_000]
    )

    s_conf = Simulation(
        situation={
            "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000, 2025: 5_000},
                },
                "tu_b": {
                    "members": ["b"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000, 2025: 5_000},
                },
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
            },
        }
    )
    with pytest.raises(SituationParsingError):
        SimulationBuilder().build_from_entities(
            s_conf.tax_benefit_system,
            {
                "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
                "tax_units": {
                    "tu_a": {
                        "members": ["a"],
                        "spouse_separate_adjusted_gross_income": {
                            "month:2024-01:24": 30_000
                        },
                    },
                    "tu_b": {
                        "members": ["b"],
                        "spouse_separate_adjusted_gross_income": {
                            "month:2024-01:24": 30_000,
                            2026: 6_000,
                        },
                    },
                },
                "households": {
                    "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                    "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
                },
            },
            simulation=s_conf,
        )

    # Stale federal comparison marker after branch mutation still enforces § 63(c)(6)(A).
    tx_pair = {
        "people": {
            "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
        },
        "tax_units": {
            "tu_a": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
            "tu_b": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
        },
        "marital_units": {"mu": {"members": ["a", "b"]}},
        "households": {"hh": {"members": ["a", "b"], "state_code": {2025: "TX"}}},
    }
    s_stale = Simulation(situation=tx_pair)
    s_stale.calculate("tax_liability_if_itemizing", 2025)
    br_stale = s_stale.branches["itemizing"]
    br_stale.set_input("tax_unit_itemizes", 2025, [False, True])
    br_stale.set_input("separate_filer_itemizes", 2025, [False, True])
    assert np.allclose(br_stale.calculate("standard_deduction", 2025), [0, 0])
    assert abs(float(br_stale.calculate("income_tax", 2025)[0]) - 5_914.0) < 0.01

    # Caller-owned not_itemizing branch is preserved and internal comparison branch is reused.
    s_caller = Simulation(situation=tx_pair)
    caller_br = get_override_branch(
        s_caller, "not_itemizing", 2025, {"tax_unit_itemizes": np.zeros(2, dtype=bool)}
    )
    for _ in range(4):
        s_caller.calculate("tax_liability_if_not_itemizing", 2025)
    assert s_caller.branches["not_itemizing"] is caller_br
    assert len([k for k in s_caller.branches if "not_itemizing" in k]) == 2

    # Abolished/neutralized federal election inputs do not force linked-spouse zero standard deductions.
    class NeutralizeSfi(Reform):
        def apply(self):
            self.neutralize_variable("separate_filer_itemizes")

    for abol_var, ref in (
        (
            "tax_unit_itemizes",
            Reform.from_dict(
                {"gov.abolitions.tax_unit_itemizes": {"2025-01-01.2025-12-31": True}},
                country_id="us",
            ),
        ),
        ("separate_filer_itemizes", NeutralizeSfi),
    ):
        sit_ab = {
            **tx_pair,
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    abol_var: {2025: True},
                },
                "tu_b": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    abol_var: {2025: True},
                },
            },
        }
        s_ab = Simulation(situation=sit_ab, reform=ref)
        assert np.allclose(s_ab.calculate("standard_deduction", 2025), [15_750, 15_750])

    # Axis masks handle empty tax_units={} and explicit period=None.
    s_ax_empty = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {},
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2025: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2025: "CA"}},
            },
            "axes": [
                [
                    {
                        "name": "ny_tax_unit_is_required_to_file",
                        "min": 0,
                        "max": 0,
                        "count": 1,
                        "index": 1,
                        "period": "2025",
                    }
                ]
            ],
        }
    )
    assert s_ax_empty.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        False,
    ]

    b_null = SimulationBuilder()
    b_null.set_default_period("2024")
    s_ax_null = b_null.build_from_dict(
        s_ax_empty.tax_benefit_system,
        {
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "tu_a": {"members": ["a"]},
                "tu_b": {
                    "members": ["b"],
                    "ny_tax_unit_is_required_to_file": {2025: False},
                },
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2025: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2025: "NY"}},
            },
            "axes": [
                [
                    {
                        "name": "ny_tax_unit_is_required_to_file",
                        "min": 0,
                        "max": 0,
                        "count": 1,
                        "index": 0,
                        "period": None,
                    }
                ]
            ],
        },
    )
    assert s_ax_null.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        False,
    ]

    # branch_to_determine_itemization=False performs zero income_tax calculations.
    ref_nb = Reform.from_dict(
        {
            "gov.simulation.branch_to_determine_itemization": {
                "2025-01-01.2025-12-31": False
            }
        },
        country_id="us",
    )
    s_nb = Simulation(situation=tx_pair, reform=ref_nb)
    with s_nb.count_calculations() as cnt:
        s_nb.calculate("tax_unit_itemizes", 2025)
    assert all(
        rec.get("variable") != "income_tax" for rec in cnt.to_dict().get("formulas", [])
    )


def test_auto_created_tax_unit_preserves_tuition_election_mask():
    """Auto-created tax units must not inherit another filer's tuition election."""
    s = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 35},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 16_000},
                    "qualified_tuition_expenses": {2025: 2_000},
                },
                "b": {
                    "age": {2025: 35},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 16_000},
                    "qualified_tuition_expenses": {2025: 2_000},
                },
            },
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
            "households": {
                "h_a": {"members": ["a"], "state_code": {2025: "NY"}},
                "h_b": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        }
    )
    assert s.calculate("ny_elects_tuition_credit_when_itemizing", 2025).tolist() == [
        True,
        False,
    ]
    assert np.allclose(s.calculate("ny_college_tuition_credit", 2025), [200.0, 0.0])
    assert np.allclose(s.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])


def test_tuition_election_axis_preserved_with_existing_annual_input():
    """Existing annual tuition inputs must not drop a new axis period."""
    s = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2024: 34, 2025: 35},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 16_000},
                    "qualified_tuition_expenses": {2025: 2_000},
                },
                "b": {
                    "age": {2024: 34, 2025: 35},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 16_000},
                    "qualified_tuition_expenses": {2025: 2_000},
                },
            },
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2024: False},
                },
                "tu_b": {"members": ["b"]},
            },
            "households": {
                "h_a": {"members": ["a"], "state_code": {2025: "NY"}},
                "h_b": {"members": ["b"], "state_code": {2025: "NY"}},
            },
            "axes": [
                [
                    {
                        "name": "ny_elects_tuition_credit_when_itemizing",
                        "index": 0,
                        "count": 2,
                        "min": 1,
                        "max": 1,
                        "period": "2025",
                    }
                ]
            ],
        }
    )
    assert np.allclose(s.calculate("ny_income_tax", 2025)[0::2], [1_505.0, 1_505.0])


def test_caller_branch_rebuild_inherits_annual_inputs_and_validates():
    """Rebuilding on a caller branch inherits parent annual inputs and checks conflicts."""
    from policyengine_core.errors import SituationParsingError
    from policyengine_core.simulations import SimulationBuilder

    s_reb = Simulation(
        situation={
            "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000},
                },
                "tu_b": {
                    "members": ["b"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000},
                },
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
            },
        }
    )
    br = s_reb.get_branch("caller")
    SimulationBuilder().build_from_entities(
        s_reb.tax_benefit_system,
        {
            "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "spouse_separate_adjusted_gross_income": {
                        "month:2024-01:24": 30_000
                    },
                },
                "tu_b": {
                    "members": ["b"],
                    "spouse_separate_adjusted_gross_income": {
                        "month:2024-01:24": 30_000,
                        2026: 6_000,
                    },
                },
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
            },
        },
        simulation=br,
    )
    assert np.allclose(
        br.calculate("spouse_separate_adjusted_gross_income", 2024), [5_000, 5_000]
    )
    assert np.allclose(
        br.calculate("spouse_separate_adjusted_gross_income", 2025), [25_000, 25_000]
    )

    s_conf = Simulation(
        situation={
            "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000, 2025: 5_000},
                },
                "tu_b": {
                    "members": ["b"],
                    "spouse_separate_adjusted_gross_income": {2024: 5_000, 2025: 5_000},
                },
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
            },
        }
    )
    br_conf = s_conf.get_branch("caller")
    with pytest.raises(SituationParsingError):
        SimulationBuilder().build_from_entities(
            s_conf.tax_benefit_system,
            {
                "people": {"a": {"age": {2024: 40}}, "b": {"age": {2024: 40}}},
                "tax_units": {
                    "tu_a": {
                        "members": ["a"],
                        "spouse_separate_adjusted_gross_income": {
                            "month:2024-01:24": 30_000
                        },
                    },
                    "tu_b": {
                        "members": ["b"],
                        "spouse_separate_adjusted_gross_income": {
                            "month:2024-01:24": 30_000,
                            2026: 6_000,
                        },
                    },
                },
                "households": {
                    "hh_a": {"members": ["a"], "state_code": {2024: "NY"}},
                    "hh_b": {"members": ["b"], "state_code": {2024: "NY"}},
                },
            },
            simulation=br_conf,
        )


def test_rebuild_retains_prior_year_federal_election_provenance():
    """Rebuilding with 2026 declarations must preserve 2025 explicit election masks."""
    from policyengine_core.simulations import SimulationBuilder

    s = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40, 2026: 41},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                },
                "b": {
                    "age": {2025: 40, 2026: 41},
                    "employment_income": {2025: 50_000, 2026: 50_000},
                },
            },
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE", 2026: "SEPARATE"},
                    "tax_unit_itemizes": {2025: True},
                },
                "tu_b": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE", 2026: "SEPARATE"},
                    "tax_unit_itemizes": {2025: False},
                },
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "households": {
                "h": {"members": ["a", "b"], "state_code": {2025: "TX", 2026: "TX"}}
            },
        }
    )
    tax_before = s.calculate("income_tax", 2025)
    SimulationBuilder().build_from_entities(
        s.tax_benefit_system,
        {
            "people": {"a": {}, "b": {}},
            "tax_units": {
                "tu_a": {"members": ["a"], "tax_unit_itemizes": {2026: False}},
                "tu_b": {"members": ["b"], "tax_unit_itemizes": {2026: False}},
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"]}},
        },
        s,
    )
    s.delete_arrays("income_tax", 2025)
    s.delete_arrays("standard_deduction", 2025)
    s.delete_arrays("separate_filer_itemizes", 2025)
    assert s.calculate("tax_unit_itemizes", 2025).tolist() == [True, False]
    assert np.allclose(s.calculate("standard_deduction", 2025), [0.0, 0.0])
    assert np.allclose(s.calculate("income_tax", 2025), tax_before)


def test_itemizing_caller_branch_invalidates_stale_comparison_on_input_change():
    """Updating inputs on a caller branch named 'itemizing' refreshes federal comparisons."""
    s = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 0},
                }
            },
            "tax_units": {"tu_a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    br = s.get_branch("itemizing")
    assert np.isclose(br.calculate("income_tax", 2025)[0], 3_871.5)
    br.set_input("deductible_mortgage_interest", 2025, np.array([25_000.0]))
    fresh = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 25_000},
                }
            },
            "tax_units": {"tu_a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    ).get_branch("itemizing")
    assert np.isclose(
        br.calculate("income_tax", 2025)[0], fresh.calculate("income_tax", 2025)[0]
    )


def test_uniform_false_sfi_and_abolished_itemization_in_hypothetical_branch():
    """Hypothetical federal itemizing enforces § 63(c)(6)(A) and respects abolition."""
    from policyengine_us.tools.general import get_itemization_branch

    s_co = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2025: False},
                },
                "tu_b": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2025: False},
                },
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "CO"}}},
        }
    )
    br_co = get_itemization_branch(s_co.tax_unit, 2025, itemizes=True)
    assert np.allclose(br_co.calculate("standard_deduction", 2025), [0.0, 0.0])
    assert np.allclose(
        br_co.calculate("co_income_tax", 2025), [2_181.0, 2_181.0], atol=0.5
    )

    class AbolishItemizes(Reform):
        def apply(self):
            self.neutralize_variable("tax_unit_itemizes")

    s_ab = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "tu_a": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "tu_b": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "TX"}}},
        },
        reform=AbolishItemizes,
    )
    br_ab = get_itemization_branch(s_ab.tax_unit, 2025, itemizes=True)
    assert np.allclose(br_ab.calculate("income_tax", 2025), [3_871.5, 3_871.5])
    assert np.allclose(s_ab.calculate("income_tax", 2025), [3_871.5, 3_871.5])


def test_r17_auto_created_separate_filer_and_prior_year_tuition_carryover():
    """Auto-created tax units must not inherit another filer's SFI or prior-year tuition election."""
    s_sfi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 35},
                    "employment_income": {2025: 50_000},
                    "is_separated": {2025: True},
                },
                "b": {
                    "age": {2025: 35},
                    "employment_income": {2025: 50_000},
                    "is_separated": {2025: True},
                },
            },
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "separate_filer_itemizes": {2025: True},
                },
            },
            "households": {
                "h_a": {"members": ["a"], "state_code": {2025: "TX"}},
                "h_b": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        }
    )
    assert s_sfi.calculate("separate_filer_itemizes", 2025).tolist() == [True, False]
    assert np.allclose(
        s_sfi.calculate("income_tax", 2025), [5_755.38, 3_871.5], atol=0.1
    )

    sit_prior = {
        "people": {
            "a": {
                "age": {2025: 35},
                "employment_income": {2025: 50_000},
                "deductible_mortgage_interest": {2025: 16_000},
                "qualified_tuition_expenses": {2025: 2_000},
            },
            "b": {
                "age": {2025: 35},
                "employment_income": {2025: 50_000},
                "deductible_mortgage_interest": {2025: 16_000},
                "qualified_tuition_expenses": {2025: 2_000},
            },
        },
        "tax_units": {
            "tu_a": {
                "members": ["a"],
                "ny_elects_tuition_credit_when_itemizing": {2024: True},
            },
        },
        "households": {
            "h_a": {"members": ["a"], "state_code": {2025: "NY"}},
            "h_b": {"members": ["b"], "state_code": {2025: "NY"}},
        },
    }
    s_prior = Simulation(situation=sit_prior)
    assert s_prior.calculate(
        "ny_elects_tuition_credit_when_itemizing", 2025
    ).tolist() == [
        True,
        False,
    ]
    assert np.allclose(
        s_prior.calculate("ny_college_tuition_credit", 2025), [200.0, 0.0]
    )
    assert np.allclose(s_prior.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])

    # Also verify runtime tuition-election update clears stale caches and honors month alias.
    s_rt = Simulation(
        situation={
            **sit_prior,
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
        }
    )
    assert np.allclose(s_rt.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])
    s_rt.set_input(
        "ny_elects_tuition_credit_when_itemizing", 2025, np.array([True, True])
    )
    assert np.allclose(
        s_rt.calculate("ny_college_tuition_credit", 2025), [200.0, 200.0]
    )
    assert np.allclose(s_rt.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    s_br = Simulation(
        situation={
            **sit_prior,
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu_b": {"members": ["b"]},
            },
        }
    )
    caller = s_br.get_branch("caller")
    caller.set_input(
        "ny_elects_tuition_credit_when_itemizing", "2025-01", np.array([True, True])
    )
    assert caller.calculate(
        "ny_elects_tuition_credit_when_itemizing", 2025
    ).tolist() == [
        True,
        True,
    ]


def test_r17_rebuild_provenance_isolation_and_live_superseding():
    """Child rebuilds, partial rebuilds, and builder writes after live set_input stay consistent."""
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    base_people = {
        "a": {
            "age": {2025: 35},
            "employment_income": {2025: 50_000},
            "deductible_mortgage_interest": {2025: 16_000},
            "qualified_tuition_expenses": {2025: 2_000},
        },
        "b": {
            "age": {2025: 35},
            "employment_income": {2025: 50_000},
            "deductible_mortgage_interest": {2025: 16_000},
            "qualified_tuition_expenses": {2025: 2_000},
        },
    }
    base_hh = {
        "h_a": {"members": ["a"], "state_code": {2025: "NY"}},
        "h_b": {"members": ["b"], "state_code": {2025: "NY"}},
    }
    sit_a = {
        "people": base_people,
        "tax_units": {
            "tu_a": {
                "members": ["a"],
                "ny_elects_tuition_credit_when_itemizing": {2025: True},
            },
            "tu_b": {"members": ["b"]},
        },
        "households": base_hh,
    }
    sit_b = {
        "people": base_people,
        "tax_units": {
            "tu_a": {"members": ["a"]},
            "tu_b": {
                "members": ["b"],
                "ny_elects_tuition_credit_when_itemizing": {2025: True},
            },
        },
        "households": base_hh,
    }
    s_parent = Simulation(situation=sit_a)
    child = s_parent.get_branch("caller")
    SimulationBuilder().build_from_entities(
        s_parent.tax_benefit_system, sit_b, simulation=child
    )
    assert s_parent.calculate(
        "ny_elects_tuition_credit_when_itemizing", 2025
    ).tolist() == [
        True,
        False,
    ]
    assert np.allclose(s_parent.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])
    assert child.calculate(
        "ny_elects_tuition_credit_when_itemizing", 2025
    ).tolist() == [
        False,
        True,
    ]

    # Partial rebuild preserving A's 2025 election while adding A's 2026 and B's 2025.
    s_part = Simulation(situation=sit_a)
    sit_part2 = {
        "people": base_people,
        "tax_units": {
            "tu_a": {
                "members": ["a"],
                "ny_elects_tuition_credit_when_itemizing": {2026: False},
            },
            "tu_b": {
                "members": ["b"],
                "ny_elects_tuition_credit_when_itemizing": {2025: True},
            },
        },
        "households": base_hh,
    }
    SimulationBuilder().build_from_entities(
        s_part.tax_benefit_system, sit_part2, simulation=s_part
    )
    assert s_part.calculate(
        "ny_elects_tuition_credit_when_itemizing", 2025
    ).tolist() == [
        True,
        True,
    ]
    assert np.allclose(s_part.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # Builder write supersedes older live set_input provenance.
    sit_req_base = {
        "people": {
            "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
        },
        "tax_units": {"tu_a": {"members": ["a"]}, "tu_b": {"members": ["b"]}},
        "households": base_hh,
    }
    sit_req_b_false = {
        "people": sit_req_base["people"],
        "tax_units": {
            "tu_a": {"members": ["a"]},
            "tu_b": {
                "members": ["b"],
                "ny_tax_unit_is_required_to_file": {2025: False},
            },
        },
        "households": base_hh,
    }
    s_live = Simulation(situation=sit_req_base)
    s_live.set_input("ny_tax_unit_is_required_to_file", 2025, np.array([True, True]))
    SimulationBuilder().build_from_entities(
        s_live.tax_benefit_system, sit_req_b_false, simulation=s_live
    )
    assert s_live.calculate("ny_tax_unit_is_required_to_file", 2025).tolist() == [
        True,
        False,
    ]


def test_r17_first_time_input_freshness_claim_of_right_names_and_nested_clone():
    """Verify first-time input freshness, caller claim_of_right branch names, and nested clones."""
    from policyengine_us.tools.general import get_itemization_branch

    # First-time input introduction invalidates cached federal comparison branch.
    s_ft = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {"tu_a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    br_ft = s_ft.get_branch("itemizing")
    get_itemization_branch(br_ft.tax_unit, 2025, True)
    br_ft.set_input("deductible_mortgage_interest", 2025, np.array([25_000.0]))
    assert np.isclose(br_ft.calculate("income_tax", 2025)[0], 2_674.98, atol=0.1)

    # Caller-owned claim_of_right_* branch names do not force parent election.
    s_cor = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "a_return": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "state_and_local_sales_tax": {2025: 0},
                },
                "b_return": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "state_and_local_sales_tax": {2025: 0},
                },
            },
            "marital_units": {"couple": {"members": ["a", "b"]}},
            "households": {"home": {"members": ["a", "b"], "state_code": {2025: "TX"}}},
        }
    )
    assert np.allclose(s_cor.calculate("income_tax", 2025), [3_871.5, 3_871.5])
    for bname in ("claim_of_right_credit", "claim_of_right_deduction"):
        cbr = s_cor.get_branch(bname)
        cbr.set_input(
            "deductible_mortgage_interest", 2025, np.array([25_000.0, 25_000.0])
        )
        assert np.allclose(
            cbr.calculate("income_tax", 2025), [2_761.5, 2_761.5], atol=0.1
        )

    # Nested federal comparison does not overwrite caller-owned clone named "itemizing".
    s_nest = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {"tu_a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    s_nest.get_branch("itemizing")
    comp = get_itemization_branch(s_nest.tax_unit, 2025, True)
    user = comp.get_branch("itemizing")
    get_itemization_branch(comp.tax_unit, 2025, True)
    assert comp.branches["itemizing"] is user


def test_r18_ny_and_federal_branch_regressions():
    """R18 regressions for all 9 R17 P1s and P2 #1."""
    import numpy as np
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.tools.general import get_itemization_branch

    def _ny_filer():
        return {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "deductible_mortgage_interest": {2025: 16_000},
            "qualified_tuition_expenses": {2025: 2_000},
        }

    # P1 #1a: Prior-year tuition elections in different years (2023 & 2024) both carry over to 2025.
    s1a = Simulation(
        situation={
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2023: True},
                },
                "b": {
                    "members": ["b"],
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        }
    )
    assert list(s1a.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        True,
    ]
    assert np.allclose(s1a.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # P1 #1b: Current-year election for B does not suppress A's prior-year carryover.
    s1b = Simulation(
        situation={
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "b": {
                    "members": ["b"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        }
    )
    assert list(s1b.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        True,
    ]
    assert np.allclose(s1b.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # P1 #2: Prior-year tuition carryover respects current-year NY residency (defined_for).
    s2 = Simulation(
        situation={
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "b": {"members": ["b"]},
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2024: "NY", 2025: "TX"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        }
    )
    assert list(s2.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        False,
    ]

    # P1 #3: Wage axis on auto-created tax unit C preserves A's prior-year NY tuition & federal flag.
    s3_ny = Simulation(
        situation={
            "people": {
                "a": _ny_filer(),
                "b": {"age": {2025: 40}},
                "c": {"age": {2025: 40}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "b": {"members": ["b"]},
            },
            "households": {
                "h": {"members": ["a", "b", "c"], "state_code": {2025: "NY"}}
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 50_000,
                        "max": 60_000,
                        "count": 2,
                        "index": 2,
                        "period": 2025,
                    }
                ]
            ],
        }
    )
    tax_s3 = s3_ny.calculate("ny_income_tax", 2025)
    assert np.allclose([tax_s3[0], tax_s3[3]], [1_505.0, 1_505.0])

    s3_fed = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}},
                "c": {"age": {2025: 40}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2024: True},
                    "state_and_local_sales_tax": {2025: 0},
                },
                "b": {"members": ["b"]},
            },
            "households": {
                "h": {"members": ["a", "b", "c"], "state_code": {2025: "TX"}}
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 50_000,
                        "max": 60_000,
                        "count": 2,
                        "index": 2,
                        "period": 2025,
                    }
                ]
            ],
        }
    )
    fed_s3 = s3_fed.calculate("income_tax", 2025)
    assert np.allclose([fed_s3[0], fed_s3[3]], [5_914.0, 5_914.0], atol=0.05)

    # P1 #4: Parent live update does not mutate cloned child's _ltss_set_input_seq.
    s4 = Simulation(
        situation={
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        }
    )
    s4.set_input("ny_elects_tuition_credit_when_itemizing", 2025, [False, False])
    ch4 = s4.get_branch("ch")
    SimulationBuilder().build_from_entities(
        ch4.tax_benefit_system,
        {
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                }
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        },
        simulation=ch4,
    )
    s4.set_input("ny_elects_tuition_credit_when_itemizing", 2025, [True, True])
    assert np.allclose(ch4.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])

    # P1 #5: Caller-branch live write is not masked by later default-tier rebuild (incl. grandchild).
    s5 = Simulation(
        situation={
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        }
    )
    br5 = s5.get_branch("caller")
    br5.set_input("ny_elects_tuition_credit_when_itemizing", 2025, [True, False])
    SimulationBuilder().build_from_entities(
        br5.tax_benefit_system,
        {
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {
                "a": {"members": ["a"]},
                "b": {
                    "members": ["b"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        },
        simulation=br5,
    )
    assert list(br5.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        False,
    ]
    assert np.allclose(br5.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])
    gc5 = br5.get_branch("grandchild")
    assert list(gc5.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        False,
    ]
    assert np.allclose(gc5.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])

    # P1 #6: Rebuilding already-calculated root invalidates stale NY credits and tax.
    s6 = Simulation(
        situation={
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                }
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        }
    )
    assert np.allclose(s6.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0])
    tu_ids_6 = list(s6.tax_unit.ids)
    SimulationBuilder().build_from_entities(
        s6.tax_benefit_system,
        {
            "people": {"a": _ny_filer(), "b": _ny_filer()},
            "tax_units": {
                tu_ids_6[0]: {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                tu_ids_6[1]: {
                    "members": ["b"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "NY"}},
                "hb": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        },
        simulation=s6,
    )
    assert np.allclose(s6.calculate("ny_college_tuition_credit", 2025), [200.0, 200.0])
    assert np.allclose(s6.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # P1 #7: Deleting mortgage interest invalidates cached federal itemization comparison.
    s7 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 25_000},
                }
            },
            "tax_units": {
                "a": {"members": ["a"], "state_and_local_sales_tax": {2025: 0}}
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    br7 = s7.get_branch("itemizing")
    get_itemization_branch(br7.tax_unit, 2025, True).calculate("income_tax", 2025)
    br7.delete_arrays("deductible_mortgage_interest", 2025)
    assert np.allclose(br7.calculate("income_tax", 2025), [3_871.5], atol=0.05)

    # P1 #8: Section 1341 comparisons refresh after input changes and isolate caller mutations.
    s8 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "claim_of_right_repayment": {2025: 5_000},
                }
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "state_and_local_sales_tax": {2025: 0},
                    "claim_of_right_prior_year_tax_decrease": {2025: 300},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    br8 = s8.get_branch("work")
    br8.calculate("income_tax", 2025)
    br8.set_input("deductible_mortgage_interest", 2025, [25_000.0])
    assert np.allclose(br8.calculate("income_tax", 2025), [2_161.5], atol=0.05)

    s8.calculate("income_tax", 2025)
    s8.set_input("deductible_mortgage_interest", 2025, [25_000.0])
    s8.drop_computed_arrays()
    assert np.allclose(s8.calculate("income_tax", 2025), [2_161.5], atol=0.05)

    # Mutating registered claim_of_right_deduction leaves parent unaffected & keeps registration.
    ded_br = s8.branches["claim_of_right_deduction"]
    ded_br.set_input("deductible_mortgage_interest", 2025, [0.0])
    s8.drop_computed_arrays()
    assert np.allclose(s8.calculate("income_tax", 2025), [2_161.5], atol=0.05)
    s8.calculate("income_tax", 2024)
    assert s8.branches["claim_of_right_deduction"] is ded_br

    # P1 #9: Ancestor branches named "itemizing" or "claim_of_right_deduction" never collide.
    s9 = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {"members": ["a"], "state_and_local_sales_tax": {2025: 0}}
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    outer_it = s9.get_branch("itemizing")
    outer_it.set_input("deductible_mortgage_interest", 2025, [100.0])
    child_it = outer_it.get_branch("child")
    child_it.set_input("deductible_mortgage_interest", 2025, [25_000.0])
    assert np.allclose(child_it.calculate("income_tax", 2025), [2_761.5], atol=0.05)

    s9_cor = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "claim_of_right_repayment": {2025: 5_000},
                }
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "state_and_local_sales_tax": {2025: 0},
                    "claim_of_right_prior_year_tax_decrease": {2025: 300},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    outer_cor = s9_cor.get_branch("claim_of_right_deduction")
    outer_cor.set_input("deductible_mortgage_interest", 2025, [100.0])
    child_cor = outer_cor.get_branch("child")
    child_cor.set_input("deductible_mortgage_interest", 2025, [25_000.0])
    assert np.allclose(child_cor.calculate("income_tax", 2025), [2_161.5], atol=0.05)

    # P2 #1: Successive mortgage updates do not accumulate comparison branches.
    s_acc = Simulation(
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {"members": ["a"], "state_and_local_sales_tax": {2025: 0}}
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    for amt in (10_000, 15_000, 20_000, 25_000, 30_000, 35_000):
        s_acc.set_input("deductible_mortgage_interest", 2025, [float(amt)])
        get_itemization_branch(s_acc.tax_unit, 2025, True).calculate("income_tax", 2025)
    assert list(s_acc.branches) == ["itemizing"]


def test_r19_axis_rebuild_and_branch_cleanup():
    """R19 regressions: entity-scoped buffer padding before axis expansion,
    reform formula precedence over historical carryover, partial/deleted/branch
    rebuilds, and cleanup of failed comparison branch initializations."""
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_core.variables import Variable
    from policyengine_us.entities import TaxUnit
    from policyengine_us.system import system as pe_sys
    from policyengine_us.tools.general import (
        get_claim_of_right_branch,
        get_itemization_branch,
    )

    # P1 #1: Tax-unit padding never corrupts marital-unit inputs under axes.
    s_mu = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}},
            },
            "marital_units": {
                "m": {"members": ["a", "b"], "marital_unit_weight": {2025: 3}}
            },
            "tax_units": {
                "tu1": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "tu2": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "households": {"hh": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 40_000,
                        "max": 50_000,
                        "count": 2,
                        "period": 2025,
                    }
                ]
            ],
        }
    )
    assert np.allclose(s_mu.calculate("marital_unit_weight", 2025), [3.0, 3.0])

    # P1 #2: Short tax-unit buffers pad before expand_axes and _check_entity_inputs.
    s_ax3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "home_mortgage_interest": {2025: 16_000},
                },
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "c": {"age": {2025: 35}, "employment_income": {2025: 30_000}},
            },
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {"members": ["b"]},
            },
            "households": {
                "hh": {"members": ["a", "b", "c"], "state_code": {2025: "NY"}}
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 40_000,
                        "max": 60_000,
                        "count": 3,
                        "period": 2025,
                    }
                ]
            ],
        }
    )
    assert (
        list(s_ax3.calculate("ny_elects_tuition_credit_when_itemizing", 2025))
        == [
            True,
            False,
            False,
        ]
        * 3
    )

    s_ax_el = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 30_000}},
            },
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
            "households": {"hh": {"members": ["a", "b"], "state_code": {2025: "NY"}}},
            "axes": [
                [
                    {
                        "name": "ny_elects_tuition_credit_when_itemizing",
                        "min": 0,
                        "max": 1,
                        "count": 2,
                        "period": 2025,
                    }
                ]
            ],
        }
    )
    assert list(s_ax_el.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        False,
        True,
        False,
    ]

    # P1 #4: Active reform formula takes precedence over historical carryover.
    class ForceFalseTuition(Reform):
        def apply(self):
            class ny_elects_tuition_credit_when_itemizing(Variable):
                value_type = bool
                entity = TaxUnit
                definition_period = "year"
                label = "NY elects tuition credit when itemizing"

                def formula_2025(tax_unit, period, parameters):
                    return np.zeros(tax_unit.count, dtype=bool)

            self.update_variable(ny_elects_tuition_credit_when_itemizing)

    two_people = {
        "a": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "home_mortgage_interest": {2025: 16_000},
        },
        "b": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "home_mortgage_interest": {2025: 16_000},
        },
    }
    two_hhs = {
        "hh1": {"members": ["a"], "state_code": {2025: "NY"}},
        "hh2": {"members": ["b"], "state_code": {2025: "NY"}},
    }
    s_ref = Simulation(
        reform=ForceFalseTuition,
        situation={
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_hhs,
        },
    )
    assert list(s_ref.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        False,
    ]
    assert np.allclose(s_ref.calculate("ny_income_tax", 2025), [1_595.0, 1_595.0])

    # P1 #5: Partial rebuild with month alias "2025-01" is not blocked by omitted placeholder.
    s_rb = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_hhs,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2026: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {"2025-01": True},
                },
            },
            "households": two_hhs,
        },
        simulation=s_rb,
    )
    s_rb.drop_computed_arrays()
    assert list(s_rb.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        True,
    ]
    assert np.allclose(s_rb.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # P1 #6: Deleted builder provenance does not suppress prior-year carryover on rebuild.
    s_del = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2024: True, 2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_hhs,
        },
    )
    s_del.get_holder("ny_elects_tuition_credit_when_itemizing").delete_arrays(2025)
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2026: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
            "households": two_hhs,
        },
        simulation=s_del,
    )
    s_del.drop_computed_arrays()
    assert list(s_del.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        True,
    ]
    assert np.allclose(s_del.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # P1 #7: Mixed-period rebuild on caller branch does not copy caller overrides to default.
    s_br = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: False},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: False},
                },
            },
            "households": two_hhs,
        },
    )
    br = s_br.get_branch("caller")
    br.set_input(
        "ny_elects_tuition_credit_when_itemizing", 2025, np.array([True, False])
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2026: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2027: True},
                },
            },
            "households": two_hhs,
        },
        simulation=br,
    )
    br.get_holder("ny_elects_tuition_credit_when_itemizing").delete_arrays(
        2025, branch_name="caller"
    )
    br.drop_computed_arrays()
    assert list(br.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        False,
    ]
    assert np.allclose(br.calculate("ny_income_tax", 2025), [1_595.0, 1_595.0])

    # P2 #1: Failed comparison branch initialization cleans up newly registered branch.
    orig_set_input = Simulation.set_input

    def _boom(self, *args, **kwargs):
        raise RuntimeError("injected set_input failure")

    Simulation.set_input = _boom
    try:
        for _ in range(3):
            for fn in (get_itemization_branch, get_claim_of_right_branch):
                try:
                    fn(s_mu.tax_unit, 2025, True)
                except RuntimeError:
                    pass
        assert len(s_mu.branches) == 0
    finally:
        Simulation.set_input = orig_set_input
    assert get_itemization_branch(s_mu.tax_unit, 2025, True).branch_name == "itemizing"
    assert (
        get_claim_of_right_branch(s_mu.tax_unit, 2025, True).branch_name
        == "claim_of_right_credit"
    )


def test_r20_regressions():
    """R20 regressions covering all 10 R19 P1s and both P2s."""
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.model_api import TaxUnit, Variable
    from policyengine_us.system import system as pe_sys

    # P1 #1: Tax-unit padding does not alter unrelated federal variables for auto-created units.
    s_p1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "is_separated": {2025: True},
                },
                "b": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "is_separated": {2025: True},
                },
            },
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "tax_unit_weight": {2025: 3},
                    "tax_unit_is_filer": {2025: True},
                    "standard_deduction": {2025: 15_750},
                }
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        }
    )
    assert np.allclose(s_p1.calculate("tax_unit_weight", 2025), [3.0, 3.0])
    assert list(s_p1.calculate("tax_unit_is_filer", 2025)) == [True, True]
    assert np.allclose(s_p1.calculate("standard_deduction", 2025), [15_750.0, 15_750.0])
    assert np.allclose(s_p1.calculate("income_tax", 2025), [3_871.5, 3_871.5])

    s_p1_fs = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "is_separated": {2025: True},
                },
                "b": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "is_separated": {2025: True},
                },
            },
            "tax_units": {
                "tu1": {"members": ["a"], "filing_status": {2025: "SEPARATE"}}
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        }
    )
    assert list(s_p1_fs.calculate("filing_status", 2025).decode_to_str()) == [
        "SEPARATE",
        "SEPARATE",
    ]

    # P1 #2 & P1 #3: Single-period "2025-01" rebuild and reordered rebuild preserve elections.
    two_people = {
        "a": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "home_mortgage_interest": {2025: 16_000},
        },
        "b": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "home_mortgage_interest": {2025: 16_000},
        },
    }
    two_hhs = {
        "hh1": {"members": ["a"], "state_code": {2025: "NY"}},
        "hh2": {"members": ["b"], "state_code": {2025: "NY"}},
    }
    s_p2 = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_hhs,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {"2025-01": True},
                },
            },
            "households": two_hhs,
        },
        simulation=s_p2,
    )
    s_p2.drop_computed_arrays()
    assert list(s_p2.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        True,
    ]
    assert np.allclose(s_p2.calculate("ny_income_tax", 2025), [1_595.0, 1_505.0])

    s_p3 = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_hhs,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_people,
            "tax_units": {
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {"2025-01": True},
                },
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2026: True},
                },
            },
            "households": two_hhs,
        },
        simulation=s_p3,
    )
    s_p3.drop_computed_arrays()
    assert list(s_p3.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        True,
    ]
    assert np.allclose(s_p3.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # Static policy examples for R19 P1 #4-#7 live in ny_itemizes.yaml and tax_unit_itemizes.yaml.
    # P1 #8: Reformed tax_unit_itemizes=False leaves separate_filer_itemizes=False.
    class ForceFalseFedItemizes(Reform):
        def apply(self):
            class tax_unit_itemizes(Variable):
                value_type = bool
                entity = TaxUnit
                definition_period = "year"
                label = "Tax unit itemizes"

                def formula_2025(tax_unit, period, parameters):
                    return np.zeros(tax_unit.count, dtype=bool)

            self.update_variable(tax_unit_itemizes)

    s_p8 = Simulation(
        reform=ForceFalseFedItemizes,
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 25_000},
                },
                "b": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 25_000},
                },
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "state_and_local_sales_tax": {2025: 0},
                },
                "tu2": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "state_and_local_sales_tax": {2025: 0},
                },
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        },
    )
    assert list(s_p8.calculate("tax_unit_itemizes", 2025)) == [False, False]
    assert list(s_p8.calculate("separate_filer_itemizes", 2025)) == [False, False]
    assert np.allclose(s_p8.calculate("standard_deduction", 2025), [15_750.0, 15_750.0])
    assert np.allclose(s_p8.calculate("income_tax", 2025), [3_871.5, 3_871.5])

    # P1 #9: separate_filer_itemizes remains exportable in true_input_variables and to_input_dict().
    s_p9 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "is_separated": {2025: True},
                }
            },
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2025: True},
                }
            },
            "households": {"hh": {"members": ["a"], "state_code": {2025: "TX"}}},
        }
    )
    assert "separate_filer_itemizes" in s_p9.true_input_variables
    exported = s_p9.to_input_dict()
    assert exported.get("separate_filer_itemizes") == {"2025": [True]}
    s_p9_rt = Simulation(situation=exported)
    assert list(s_p9_rt.calculate("separate_filer_itemizes", 2025)) == [True]
    assert float(s_p9_rt.calculate("standard_deduction", 2025)[0]) == pytest.approx(0.0)

    # P1 #10: Tuition carryover hook respects Core's calculate_output restriction.
    class ForwardingCalcOutTuition(Reform):
        def apply(self):
            class ny_elects_tuition_credit_when_itemizing(Variable):
                value_type = bool
                entity = TaxUnit
                definition_period = "year"
                label = "NY elects tuition credit when itemizing"

                def calculate_output(simulation, variable_name, period):
                    return simulation.calculate_add(variable_name, period)

            self.update_variable(ny_elects_tuition_credit_when_itemizing)

    s_p10 = Simulation(
        reform=ForwardingCalcOutTuition,
        situation={
            "people": two_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_hhs,
        },
    )
    assert list(s_p10.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        False,
    ]
    assert np.allclose(s_p10.calculate("ny_income_tax", 2025), [1_595.0, 1_595.0])

    # P2 #1: Unrelated builds and unrelated deletions do not grow provenance histories.
    tx_simple = {
        "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
        "tax_units": {"tu": {"members": ["a"]}},
        "households": {"hh": {"members": ["a"], "state_code": {2025: "TX"}}},
    }
    s_p21 = SimulationBuilder().build_from_entities(pe_sys, tx_simple)
    for _ in range(10):
        SimulationBuilder().build_from_entities(pe_sys, tx_simple, simulation=s_p21)
    assert not getattr(s_p21, "_ltss_builder_history", None)
    age_h = s_p21.get_holder("age")
    for _ in range(100):
        age_h.delete_arrays(2024)
    assert not getattr(age_h, "_ltss_del_events", None)


def test_r21_regressions():
    """Verify R20 dynamic regressions: multi-unit broadcast, identical alias rebuilds,
    axis/partial-ID/failed reorders, clone delete isolation, defined_for & default_value
    reforms, calculate_output+formula, mixed-year to_input_dict export, and history compaction."""
    from policyengine_core.errors import SituationParsingError
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.variables import Variable
    from policyengine_us.entities import TaxUnit
    from policyengine_us.system import system as pe_sys

    # P1 #1: 4 separated adults declaring 2 tax units preserve Core broadcast for unrelated inputs
    s4 = Simulation(
        situation={
            "people": {
                k: {"age": {2025: 40}, "employment_income": {2025: 50_000}}
                for k in ("a", "b", "c", "d")
            },
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "tax_unit_weight": {2025: 3},
                    "tax_unit_is_filer": {2025: True},
                    "standard_deduction": {2025: 15_750},
                },
                "tu_b": {
                    "members": ["b"],
                    "tax_unit_weight": {2025: 3},
                    "tax_unit_is_filer": {2025: True},
                    "standard_deduction": {2025: 15_750},
                },
            },
            "households": {
                f"hh_{k}": {"members": [k], "state_code": {2025: "TX"}}
                for k in ("a", "b", "c", "d")
            },
        }
    )
    assert list(s4.calculate("tax_unit_weight", 2025)) == pytest.approx([3, 3, 3, 3])
    assert list(s4.calculate("tax_unit_is_filer", 2025)) == [True, True, True, True]
    assert list(s4.calculate("standard_deduction", 2025)) == pytest.approx(
        [15_750, 15_750, 15_750, 15_750]
    )
    assert list(s4.calculate("income_tax", 2025)) == pytest.approx(
        [3_871.5, 3_871.5, 3_871.5, 3_871.5], abs=0.05
    )

    two_ny_people = {
        "a": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "deductible_mortgage_interest": {2025: 16_000},
        },
        "b": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "deductible_mortgage_interest": {2025: 16_000},
        },
    }
    two_ny_hhs = {
        "hh_a": {"members": ["a"], "state_code": {2025: "NY"}},
        "hh_b": {"members": ["b"], "state_code": {2025: "NY"}},
    }

    # P1 #2: Identical January alias keys on every tax unit apply cleanly over partial placeholders
    s_jan = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {"2025-01": True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {"2025-01": True},
                },
            },
            "households": two_ny_hhs,
        },
        simulation=s_jan,
    )
    assert list(s_jan.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        True,
    ]
    assert np.allclose(s_jan.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # P1 #3: Reordering tax units under axes preserves retained elections
    ax_wages = [
        [
            {
                "name": "employment_income",
                "min": 50_000,
                "max": 55_000,
                "count": 2,
                "period": 2025,
            }
        ]
    ]
    s_ax = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
            "axes": ax_wages,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
            "axes": ax_wages,
        },
        simulation=s_ax,
    )
    assert list(s_ax.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        True,
        False,
        True,
    ]

    # P1 #4: Changing one tax-unit ID does not transfer election to unrelated retained filer
    s_part = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: False},
                },
            },
            "households": two_ny_hhs,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
                "tu3": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
        simulation=s_part,
    )
    assert list(s_part.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        False,
    ]
    assert float(s_part.calculate("ny_income_tax", 2025)[0]) == pytest.approx(1_595.0)

    # P1 #5: Failed reordered rebuild rolls back tracked holder arrays
    s_fail = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu_b": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: False},
                },
            },
            "households": two_ny_hhs,
        },
    )
    with pytest.raises(SituationParsingError):
        SimulationBuilder().build_from_entities(
            pe_sys,
            {
                "people": two_ny_people,
                "tax_units": {
                    "tu_b": {
                        "members": ["b"],
                        "ny_allowable_college_tuition_expenses": {
                            "2025-01": 1_000,
                            "month:2025-01:2": 9_999,
                        },
                    },
                    "tu_a": {"members": ["a"]},
                },
                "households": two_ny_hhs,
            },
            simulation=s_fail,
        )
    s_fail.drop_computed_arrays()
    assert list(s_fail.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        False,
    ]

    # P1 #6: Deleting input on clone does not mutate parent simulation's _ltss_del_events
    s_par = Simulation(
        situation={
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
            },
            "households": two_ny_hhs,
        }
    )
    s_par.get_holder("ny_elects_tuition_credit_when_itemizing").delete_arrays(2023)
    s_cl = s_par.clone(clone_tax_benefit_system=False)
    s_cl.get_holder("ny_elects_tuition_credit_when_itemizing").delete_arrays(2025)
    s_par.drop_computed_arrays()
    assert list(s_par.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        True,
    ]
    assert np.allclose(s_par.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0])

    # P1 #10: defined_for reform on tax_unit_itemizes is honored by separate_filer_itemizes
    class NycOnlyFedItemizes(Reform):
        def apply(self):
            class tax_unit_itemizes(Variable):
                defined_for = "in_nyc"

            self.update_variable(tax_unit_itemizes)

    s_df = Simulation(
        reform=NycOnlyFedItemizes,
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 25_000},
                },
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "tax_units": {
                "tu1": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "tu2": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        },
    )
    assert list(s_df.calculate("separate_filer_itemizes", 2025)) == [False, False]
    assert list(s_df.calculate("standard_deduction", 2025)) == pytest.approx(
        [15_750, 15_750]
    )

    # P1 #11: Reformed default_value and defined_for on separate_filer_itemizes are honored
    class DefaultTrueSfi(Reform):
        def apply(self):
            class separate_filer_itemizes(Variable):
                default_value = True

            self.update_variable(separate_filer_itemizes)

    s_def_t = Simulation(
        reform=DefaultTrueSfi,
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "tu": {"members": ["a"], "filing_status": {2025: "SEPARATE"}}
            },
            "households": {"hh": {"members": ["a"], "state_code": {2025: "TX"}}},
        },
    )
    assert bool(s_def_t.calculate("separate_filer_itemizes", 2025)[0]) is True

    class NycOnlySfi(Reform):
        def apply(self):
            class separate_filer_itemizes(Variable):
                defined_for = "in_nyc"

            self.update_variable(separate_filer_itemizes)

    s_nyc_sfi = Simulation(
        reform=NycOnlySfi,
        situation={
            "people": {"a": {"age": {2025: 40}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "tu": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2024: True},
                }
            },
            "households": {"hh": {"members": ["a"], "state_code": {2025: "TX"}}},
        },
    )
    assert bool(s_nyc_sfi.calculate("separate_filer_itemizes", 2025)[0]) is False

    # P1 #12: Forwarding calculate_output does not suppress active formula on omitted rows
    class FormulaAndCalcOutTuition(Reform):
        def apply(self):
            class ny_elects_tuition_credit_when_itemizing(Variable):
                value_type = bool
                entity = TaxUnit
                definition_period = "year"
                label = "NY elects tuition credit when itemizing"

                def formula_2025(tax_unit, period, parameters):
                    return np.ones(tax_unit.count, dtype=bool)

                def calculate_output(simulation, variable_name, period):
                    return simulation.calculate_add(variable_name, period)

            self.update_variable(ny_elects_tuition_credit_when_itemizing)

    s_fc = Simulation(
        reform=FormulaAndCalcOutTuition,
        situation={
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: False},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
    )
    assert list(s_fc.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        True,
    ]
    assert np.allclose(s_fc.calculate("ny_income_tax", 2025), [1_595.0, 1_505.0])

    # P1 #13: Mixed-year to_input_dict() export preserves omitted vs explicit rows on reload
    s_exp = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2024: True},
                },
                "tu2": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2025: True},
                },
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        }
    )
    assert list(s_exp.calculate("separate_filer_itemizes", 2025)) == [True, True]
    import json as _json_r21

    exp_d = _json_r21.loads(_json_r21.dumps(s_exp.to_input_dict()))
    exp_d["filing_status"] = {"2025": ["SEPARATE", "SEPARATE"]}
    exp_d["state_code"] = {"2025": ["TX", "TX"]}
    reloaded = Simulation(situation=exp_d)
    assert list(reloaded.calculate("separate_filer_itemizes", 2025)) == [True, True]
    assert np.allclose(
        reloaded.calculate("income_tax", 2025),
        s_exp.calculate("income_tax", 2025),
        atol=0.05,
    )
    # NY tuition election carry-over also survives to_input_dict() JSON round-trip
    s_ny_exp = Simulation(
        situation={
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: False},
                },
            },
            "households": two_ny_hhs,
        }
    )
    ny_exp_d = _json_r21.loads(_json_r21.dumps(s_ny_exp.to_input_dict()))
    ny_exp_d["state_code"] = {"2025": ["NY", "NY"]}
    ny_exp_d["deductible_mortgage_interest"] = {"2025": [16_000, 16_000]}
    ny_exp_d["ny_allowable_college_tuition_expenses"] = {"2025": [2_000, 2_000]}
    ny_reloaded = Simulation(situation=ny_exp_d)
    assert list(
        ny_reloaded.calculate("ny_elects_tuition_credit_when_itemizing", 2025)
    ) == [True, False]
    assert np.allclose(
        ny_reloaded.calculate("ny_income_tax", 2025),
        s_ny_exp.calculate("ny_income_tax", 2025),
        atol=0.05,
    )

    # P2 #1: Repeated identical tracked builds compact provenance history to length 1
    tracked_sit = {
        "people": two_ny_people,
        "tax_units": {
            "tu1": {
                "members": ["a"],
                "ny_allowable_college_tuition_expenses": {2025: 2_000},
                "ny_elects_tuition_credit_when_itemizing": {2025: True},
            },
            "tu2": {"members": ["b"]},
        },
        "households": two_ny_hhs,
    }
    s_cmp = SimulationBuilder().build_from_entities(pe_sys, tracked_sit)
    for _ in range(10):
        SimulationBuilder().build_from_entities(pe_sys, tracked_sit, simulation=s_cmp)
    assert len(getattr(s_cmp, "_ltss_builder_history", ())) == 1


def test_r22_regressions():
    """Verify all 15 P1s and P2 #1 from Round 21 review."""
    import pandas as pd
    from policyengine_core.errors import SituationParsingError
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.variables import Variable
    from policyengine_us.system import system as pe_sys

    two_ny_people = {
        "a": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "deductible_mortgage_interest": {2025: 16_000},
        },
        "b": {
            "age": {2025: 40},
            "employment_income": {2025: 50_000},
            "deductible_mortgage_interest": {2025: 16_000},
        },
    }
    two_ny_hhs = {
        "hh1": {"members": ["a"], "state_code": {2025: "NY"}},
        "hh2": {"members": ["b"], "state_code": {2025: "NY"}},
    }

    # P1 #1: Failed reordered rebuild restores tax-unit IDs, memberships, and elections
    s_fail = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu_b": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
    )
    with pytest.raises(SituationParsingError):
        SimulationBuilder().build_from_entities(
            pe_sys,
            {
                "people": two_ny_people,
                "tax_units": {
                    "tu_b": {"members": ["b"]},
                    "tu_a": {
                        "members": ["a"],
                        "ny_elects_tuition_credit_when_itemizing": {
                            "bad-period": True,
                        },
                    },
                },
                "households": two_ny_hhs,
            },
            simulation=s_fail,
        )
    assert [str(u) for u in s_fail.populations["tax_unit"].ids] == ["tu_a", "tu_b"]
    assert list(
        s_fail.map_result(
            s_fail.calculate("ny_elects_tuition_credit_when_itemizing", 2025),
            "tax_unit",
            "person",
        )
    ) == [True, False]
    assert np.allclose(
        s_fail.map_result(
            s_fail.calculate("ny_income_tax", 2025), "tax_unit", "person"
        ),
        [1_505.0, 1_595.0],
        atol=0.5,
    )

    # P1 #2: Axis expansion does not alter unrelated federal tax inputs on auto-created C
    s_ax3 = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "c": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "tu_a": {"members": ["a"], "tax_unit_weight": {2025: 3}},
                "tu_b": {"members": ["b"], "tax_unit_weight": {2025: 3}},
            },
            "households": {
                "h_a": {"members": ["a"], "state_code": {2025: "TX"}},
                "h_b": {"members": ["b"], "state_code": {2025: "TX"}},
                "h_c": {"members": ["c"], "state_code": {2025: "TX"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 50_000,
                        "max": 60_000,
                        "count": 2,
                        "period": "2025",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    c_tax = s_ax3.map_result(s_ax3.calculate("income_tax", 2025), "tax_unit", "person")
    assert np.allclose([c_tax[2], c_tax[5]], [3_871.50, 3_871.50], atol=0.5)

    # P1 #3: Removing only tax unit with explicit election does not lock omitted units to default
    s_rm = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_itemizes": {2025: False},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
                "tu3": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
        simulation=s_rm,
    )
    assert list(s_rm.calculate("ny_itemizes", 2025)) == [True, True]
    assert np.allclose(
        s_rm.calculate("ny_income_tax", 2025), [1_595.0, 1_595.0], atol=0.5
    )

    # P1 #4: Replacing every tax-unit ID (or sole ID) does not transfer old elections by position
    s_rep_all = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": two_ny_people,
            "tax_units": {
                "tu3": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
                "tu4": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        },
        simulation=s_rep_all,
    )
    assert list(
        s_rep_all.calculate("ny_elects_tuition_credit_when_itemizing", 2025)
    ) == [False, False]

    s_rep_one = SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": {"a": two_ny_people["a"]},
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: True},
                }
            },
            "households": {"hh1": {"members": ["a"], "state_code": {2025: "NY"}}},
        },
    )
    SimulationBuilder().build_from_entities(
        pe_sys,
        {
            "people": {"a": two_ny_people["a"]},
            "tax_units": {
                "tu2": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                }
            },
            "households": {"hh1": {"members": ["a"], "state_code": {2025: "NY"}}},
        },
        simulation=s_rep_one,
    )
    assert list(
        s_rep_one.calculate("ny_elects_tuition_credit_when_itemizing", 2025)
    ) == [False]

    # P1 #5: Live January-alias and 2-year writes apply cleanly to omitted rows
    s_jan_live = Simulation(
        situation={
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {"2025-01": True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                },
            },
            "households": two_ny_hhs,
        }
    )
    s_jan_live.set_input(
        "ny_elects_tuition_credit_when_itemizing", "2025-01", [True, True]
    )
    assert list(
        s_jan_live.calculate("ny_elects_tuition_credit_when_itemizing", 2025)
    ) == [True, True]
    assert np.allclose(
        s_jan_live.calculate("ny_income_tax", 2025), [1_505.0, 1_505.0], atol=0.5
    )

    s_agi_live = Simulation(
        situation={
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "spouse_separate_adjusted_gross_income": {2024: 10_000},
                },
                "tu2": {"members": ["b"]},
            },
            "households": two_ny_hhs,
        }
    )
    s_agi_live.set_input(
        "spouse_separate_adjusted_gross_income",
        "month:2024-01:24",
        [30_000.0, 30_000.0],
    )
    assert np.allclose(
        s_agi_live.calculate("spouse_separate_adjusted_gross_income", 2024),
        [10_000.0, 15_000.0],
        atol=1.0,
    )
    assert np.allclose(
        s_agi_live.calculate("spouse_separate_adjusted_gross_income", 2025),
        [20_000.0, 15_000.0],
        atol=1.0,
    )

    # P1 #6: Historical 2025 spouse flag on HOH side does not trigger 2026 NY filing requirement
    s_hoh_hist = Simulation(
        situation={
            "people": {
                "hoh": {"age": {2026: 40}, "employment_income": {2026: 0}},
                "child": {"age": {2026: 5}},
                "sep": {
                    "age": {2026: 40},
                    "employment_income": {2026: 50_000},
                    "deductible_mortgage_interest": {2026: 16_000},
                },
            },
            "marital_units": {"mu": {"members": ["hoh", "sep"]}},
            "tax_units": {
                "tu1": {
                    "members": ["hoh", "child"],
                    "filing_status": {2026: "HEAD_OF_HOUSEHOLD"},
                    "separate_filer_itemizes": {2025: True},
                    "tax_unit_itemizes": {2026: False},
                    "ny_itemizes": {2026: False},
                },
                "tu2": {
                    "members": ["sep"],
                    "filing_status": {2026: "SEPARATE"},
                    "tax_unit_itemizes": {2026: False},
                    "ny_itemizes": {2026: True},
                },
            },
            "households": {
                "hh1": {"members": ["hoh", "child"], "state_code": {2026: "NY"}},
                "hh2": {"members": ["sep"], "state_code": {2026: "NY"}},
            },
        }
    )
    assert not bool(s_hoh_hist.calculate("ny_tax_unit_is_required_to_file", 2026)[0])
    assert float(s_hoh_hist.calculate("ny_deductions", 2026)[1]) == pytest.approx(
        16_000.0, abs=1.0
    )
    assert float(s_hoh_hist.calculate("ny_income_tax", 2026)[1]) == pytest.approx(
        1_671.0, abs=2.0
    )

    # P1 #7: Metadata-only tax_unit_itemizes defined_for reform keeps separate_filer_itemizes=[True, True]
    class _TuiDefinedForNyc(Reform):
        def apply(self):
            class tax_unit_itemizes(Variable):
                defined_for = "in_nyc"

            self.update_variable(tax_unit_itemizes)

    s_df_nyc = Simulation(
        reform=_TuiDefinedForNyc,
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 40_000},
                },
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "tax_units": {
                "tu1": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "tu2": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "households": {
                "hh1": {
                    "members": ["a"],
                    "state_code": {2025: "NY"},
                    "in_nyc": {2025: True},
                },
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        },
    )
    assert list(s_df_nyc.calculate("tax_unit_itemizes", 2025)) == [True, False]
    assert list(s_df_nyc.calculate("separate_filer_itemizes", 2025)) == [True, True]
    assert float(s_df_nyc.calculate("income_tax", 2025)[1]) == pytest.approx(
        5_914.0, abs=2.0
    )

    # P1 #8 & P1 #10: Active separate_filer_itemizes formula evaluates omitted rows & in linked optimizer
    class _SfiTrueFormula(Reform):
        def apply(self):
            class separate_filer_itemizes(Variable):
                def formula(tax_unit, period, parameters):
                    return np.ones(tax_unit.count, dtype=bool)

            self.update_variable(separate_filer_itemizes)

    s_sfi_f = Simulation(
        reform=_SfiTrueFormula,
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "separate_filer_itemizes": {2025: False},
                },
                "tu2": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        },
    )
    assert list(s_sfi_f.calculate("separate_filer_itemizes", 2025)) == [False, True]
    assert float(s_sfi_f.calculate("income_tax", 2025)[1]) == pytest.approx(
        5_755.38, abs=1.0
    )

    s_sfi_opt = Simulation(
        reform=_SfiTrueFormula,
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 10_000},
                },
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "tax_units": {
                "tu1": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "tu2": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        },
    )
    assert list(s_sfi_opt.calculate("tax_unit_itemizes", 2025)) == [True, True]
    assert float(s_sfi_opt.calculate("income_tax", 2025).sum()) == pytest.approx(
        10_230.36, abs=2.0
    )

    # P1 #9: Federal comparison branches honor reformed separate_filer_itemizes defined_for/default_value
    class _SfiNycDefaultTrue(Reform):
        def apply(self):
            class separate_filer_itemizes(Variable):
                defined_for = "in_nyc"
                default_value = True

            self.update_variable(separate_filer_itemizes)

    s_cmp_br = Simulation(
        reform=_SfiNycDefaultTrue,
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "tax_unit_itemizes": {2025: False},
                },
                "tu2": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "tax_unit_itemizes": {2025: False},
                },
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        },
    )
    assert np.allclose(
        s_cmp_br.calculate("tax_liability_if_not_itemizing", 2025),
        s_cmp_br.calculate("income_tax", 2025),
        atol=1.0,
    )

    # P1 #11: Linked federal optimizer honors supplied tax_liability_if_itemizing / if_not_itemizing
    s_sup_tax = Simulation(
        situation={
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "filing_status": {2025: "SEPARATE"},
                    "tax_liability_if_itemizing": {2025: 10_000},
                    "tax_liability_if_not_itemizing": {2025: 11_000},
                },
                "tu2": {
                    "members": ["b"],
                    "filing_status": {2025: "SEPARATE"},
                    "tax_liability_if_itemizing": {2025: 10_000},
                    "tax_liability_if_not_itemizing": {2025: 11_000},
                },
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "TX"}},
                "hh2": {"members": ["b"], "state_code": {2025: "TX"}},
            },
        }
    )
    assert list(s_sup_tax.calculate("tax_unit_itemizes", 2025)) == [True, True]

    # P1 #12: NY optimizer honors defined_for on ny_refundable_credits
    class _NyRefNycOnly(Reform):
        def apply(self):
            class ny_refundable_credits(Variable):
                defined_for = "in_nyc"

            self.update_variable(ny_refundable_credits)

    s_ny_ref = Simulation(
        reform=_NyRefNycOnly,
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 12_000},
                    "qualified_tuition_expenses": {2025: 10_000},
                },
                "b": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "deductible_mortgage_interest": {2025: 7_000},
                },
            },
            "marital_units": {"mu": {"members": ["a", "b"]}},
            "tax_units": {
                "tu1": {"members": ["a"], "filing_status": {2025: "SEPARATE"}},
                "tu2": {"members": ["b"], "filing_status": {2025: "SEPARATE"}},
            },
            "households": {
                "hh1": {"members": ["a"], "state_code": {2025: "NY"}},
                "hh2": {"members": ["b"], "state_code": {2025: "NY"}},
            },
        },
    )
    assert list(s_ny_ref.calculate("ny_itemizes", 2025)) == [True, True]
    assert float(s_ny_ref.calculate("ny_income_tax", 2025).sum()) == pytest.approx(
        3_575.0, abs=2.0
    )

    # P1 #13, P1 #14, P2 #1: Complete flat rebuild, all-null carryover, and flat history compaction
    base_flat = {
        "age": {2025: [40, 40]},
        "employment_income": {2025: [50_000, 50_000]},
        "deductible_mortgage_interest": {2025: [16_000, 16_000]},
        "state_code": {2025: ["NY", "NY"]},
        "ny_allowable_college_tuition_expenses": {2025: [2_000, 2_000]},
    }
    s_flat = SimulationBuilder().build_from_variables(
        pe_sys,
        {
            **base_flat,
            "ny_elects_tuition_credit_when_itemizing": {
                2024: [True, None],
                2025: [None, True],
            },
        },
    )
    SimulationBuilder().build_from_variables(
        pe_sys,
        {
            **base_flat,
            "ny_elects_tuition_credit_when_itemizing": {2025: [False, False]},
        },
        simulation=s_flat,
    )
    assert list(s_flat.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        False,
        False,
    ]
    assert s_flat.to_input_dict()["ny_elects_tuition_credit_when_itemizing"][
        "2025"
    ] == [
        False,
        False,
    ]

    s_all_null = SimulationBuilder().build_from_variables(
        pe_sys,
        {
            **base_flat,
            "ny_elects_tuition_credit_when_itemizing": {
                2024: [True, None],
                2025: [None, None],
            },
        },
    )
    assert list(
        s_all_null.calculate("ny_elects_tuition_credit_when_itemizing", 2025)
    ) == [True, False]
    assert "2025" not in s_all_null.to_input_dict().get(
        "ny_elects_tuition_credit_when_itemizing", {}
    )

    s_fcomp = SimulationBuilder().build_from_variables(
        pe_sys,
        {
            **base_flat,
            "ny_elects_tuition_credit_when_itemizing": {2025: [True, None]},
        },
    )
    for _ in range(10):
        SimulationBuilder().build_from_variables(
            pe_sys,
            {
                **base_flat,
                "ny_elects_tuition_credit_when_itemizing": {2025: [True, None]},
            },
            simulation=s_fcomp,
        )
    assert len(getattr(s_fcomp, "_ltss_builder_history", ())) == 1

    # P1 #15: DataFrame export and reload preserve sparse tuition elections
    s_df_exp = Simulation(
        situation={
            "people": two_ny_people,
            "tax_units": {
                "tu1": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2024: True},
                },
                "tu2": {
                    "members": ["b"],
                    "ny_allowable_college_tuition_expenses": {2025: 2_000},
                    "ny_elects_tuition_credit_when_itemizing": {2025: False},
                },
            },
            "households": two_ny_hhs,
        }
    )
    df_in = s_df_exp.to_input_dataframe()
    col_25 = "ny_elects_tuition_credit_when_itemizing__2025"
    assert pd.isna(df_in[col_25].iloc[0])
    assert bool(df_in[col_25].iloc[1]) is False
    df_reload = df_in.copy()
    df_reload["person_id"] = [0, 1]
    for ent in ("tax_unit", "household", "family", "spm_unit", "marital_unit"):
        df_reload[f"person_{ent}_id"] = [0, 1]
        df_reload[f"{ent}_id"] = [0, 1]
    df_reload["state_code__2025"] = ["NY", "NY"]
    df_reload["deductible_mortgage_interest__2025"] = [16_000.0, 16_000.0]
    df_reload["ny_allowable_college_tuition_expenses__2025"] = [2_000.0, 2_000.0]
    s_df_re = Simulation(
        dataset=df_reload,
        default_input_period=2025,
        default_calculation_period=2025,
    )
    assert list(s_df_re.calculate("ny_elects_tuition_credit_when_itemizing", 2025)) == [
        True,
        False,
    ]
    assert np.allclose(
        s_df_re.calculate("ny_income_tax", 2025), [1_505.0, 1_595.0], atol=0.5
    )
