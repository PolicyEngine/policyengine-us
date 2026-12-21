"""Verify VA/NY temporary comparison branches are released and results match."""

import numpy as np
import pytest

from policyengine_us import Simulation


def _all_branch_names(sim):
    names = set()
    stack = [sim]
    while stack:
        cur = stack.pop()
        for name, child in cur.branches.items():
            names.add(name)
            stack.append(child)
    return names


def test_va_eitc_or_low_income_choice_releases_comparison_branches():
    situation = {
        "people": {
            "a": {
                "age": {"2026": 66},
                "employment_income": {"2026": 15_000},
            }
        },
        "households": {"h": {"members": ["a"], "state_code": {"2026": "VA"}}},
    }
    sim = Simulation(situation=situation)
    tax = sim.calculate("va_income_tax", 2026)
    branch_names = _all_branch_names(sim)
    assert "va_claims_eitc_or_low_income_credit" not in branch_names
    assert "va_forgoes_eitc_or_low_income_credit" not in branch_names

    ro_sim = Simulation(situation=situation)
    ro_sim.make_read_only()
    assert ro_sim.calculate("va_income_tax", 2026) == pytest.approx(tax)


def test_va_preexisting_same_name_branches_preserved():
    situation = {
        "people": {
            "a": {
                "age": {"2026": 66},
                "employment_income": {"2026": 15_000},
            }
        },
        "households": {"h": {"members": ["a"], "state_code": {"2026": "VA"}}},
    }
    for read_only in (False, True):
        sim = Simulation(situation=situation)
        orig_claiming = sim.get_branch("va_claims_eitc_or_low_income_credit")
        orig_forgoing = sim.get_branch("va_forgoes_eitc_or_low_income_credit")
        if read_only:
            sim.make_read_only()
        sim.calculate("va_income_tax", 2026)
        assert sim.branches["va_claims_eitc_or_low_income_credit"] is orig_claiming
        assert sim.branches["va_forgoes_eitc_or_low_income_credit"] is orig_forgoing


def test_ny_itemizes_releases_comparison_branches_post_and_pre_2018():
    for year in (2026, 2017):
        yr = str(year)
        situation = {
            "people": {
                "a": {
                    "age": {yr: 30},
                    "employment_income": {yr: 60_000},
                    "charitable_cash_donations": {yr: 20_000},
                }
            },
            "tax_units": {
                "tu": {
                    "members": ["a"],
                    "ny_allowable_college_tuition_expenses": {yr: 10_000},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {yr: "NY"}}},
        }
        sim = Simulation(situation=situation)
        tax = sim.calculate("ny_income_tax", year)
        branch_names = _all_branch_names(sim)
        for temp_name in (
            "ny_itemizing",
            "ny_not_itemizing",
            "__ny_itemizing",
            "__ny_not_itemizing",
            "__ny_coord_not_itemizing",
        ):
            assert temp_name not in branch_names

        ro_sim = Simulation(situation=situation)
        ro_sim.make_read_only()
        assert ro_sim.calculate("ny_income_tax", year) == pytest.approx(tax)


def test_ny_preexisting_same_name_branches_preserved():
    situation = {
        "people": {
            "a": {
                "age": {"2026": 30},
                "employment_income": {"2026": 60_000},
                "charitable_cash_donations": {"2026": 20_000},
            }
        },
        "tax_units": {
            "tu": {
                "members": ["a"],
                "ny_allowable_college_tuition_expenses": {"2026": 10_000},
            }
        },
        "households": {"h": {"members": ["a"], "state_code": {"2026": "NY"}}},
    }
    for read_only in (False, True):
        sim = Simulation(situation=situation)
        orig_itemizing = sim.get_branch("ny_itemizing")
        orig_not_itemizing = sim.get_branch("ny_not_itemizing")
        if read_only:
            sim.make_read_only()
        sim.calculate("ny_itemizes", 2026)
        assert sim.branches["ny_itemizing"] is orig_itemizing
        assert sim.branches["ny_not_itemizing"] is orig_not_itemizing
        for temp_name in (
            "__ny_itemizing",
            "__ny_not_itemizing",
            "__ny_coord_not_itemizing",
        ):
            assert temp_name not in _all_branch_names(sim)


def test_ny_comparison_branch_cleanup_on_set_input_failure(monkeypatch):
    """Failed comparison-branch initialization must not leave temporary branches registered."""
    from policyengine_core.simulations import Simulation as CoreSim

    sit = {
        "people": {
            "a": {
                "age": {"2025": 40},
                "employment_income": {"2025": 50_000},
                "deductible_mortgage_interest": {"2025": 16_000},
            },
            "b": {"age": {"2025": 38}, "employment_income": {"2025": 50_000}},
        },
        "tax_units": {
            "a_return": {"members": ["a"], "filing_status": {"2025": "SEPARATE"}},
            "b_return": {"members": ["b"], "filing_status": {"2025": "SEPARATE"}},
        },
        "marital_units": {"couple": {"members": ["a", "b"]}},
        "households": {"home": {"members": ["a", "b"], "state_code": {"2025": "NY"}}},
    }
    orig_set_input = CoreSim.set_input
    for target_prefix in (
        "__ny_coord_not_itemizing",
        "__ny_itemizing",
        "__ny_not_itemizing",
    ):
        sim = Simulation(situation=sit)

        def _failing_set_input(self, variable, period, value, _pfx=target_prefix):
            if getattr(self, "branch_name", "") == _pfx:
                raise RuntimeError("injected branch set_input failure")
            return orig_set_input(self, variable, period, value)

        monkeypatch.setattr(CoreSim, "set_input", _failing_set_input)
        with pytest.raises(RuntimeError, match="injected branch set_input failure"):
            sim.calculate("ny_itemizes", 2025)
        monkeypatch.setattr(CoreSim, "set_input", orig_set_input)
        assert target_prefix not in _all_branch_names(sim)


def test_medicaid_medically_needy_parental_deeming_guard_and_precision(monkeypatch):
    calls = 0

    # Household without any blind/disabled child in a parent-interest-counting state
    sim_empty = Simulation(
        situation={
            "people": {
                "a": {"age": {"2026": 40}, "employment_income": {"2026": 12_000}}
            },
            "households": {"h": {"members": ["a"], "state_code": {"2026": "CA"}}},
        }
    )
    mn_globals = sim_empty.tax_benefit_system.variables[
        "medicaid_medically_needy_ssi_countable_income_monthly"
    ].formula.__globals__
    original_deemed = mn_globals["ssi_parental_deemed_income"]

    def counted_deemed(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original_deemed(*args, **kwargs)

    monkeypatch.setitem(mn_globals, "ssi_parental_deemed_income", counted_deemed)

    assert np.isfinite(
        sim_empty.calculate(
            "medicaid_medically_needy_ssi_countable_income_monthly", "2026-01"
        )
    ).all()
    assert calls == 0

    # Household with a disabled child in IL (counts parent interest/dividends)
    il_people = {
        "parent": {
            "age": {"2026": 40},
            "is_parent": {"2026": True},
            "employment_income": {"2026": 36_000},
            "taxable_interest_income": {"2026": 60},
            "qualified_dividend_income": {"2026": 60},
        },
        "child": {
            "age": {"2026": 9},
            "is_ssi_disabled": {"2026": True},
        },
    }
    sim_il = Simulation(
        situation={
            "people": il_people,
            "marital_units": {
                "m1": {"members": ["parent"]},
                "m2": {"members": ["child"]},
            },
            "tax_units": {"tu": {"members": ["parent", "child"]}},
            "households": {
                "h": {"members": ["parent", "child"], "state_code": {"2026": "IL"}}
            },
        }
    )
    val = sim_il.calculate(
        "medicaid_medically_needy_ssi_countable_income_monthly", "2026-01"
    )
    assert calls == 2
    assert val[1] == pytest.approx(448.50)

    # Precision invariance at income threshold with and without an unrelated
    # parental-deeming recipient household in the same simulation.
    pa_person = {
        "age": {"2026": 70},
        "employment_income": {"2026": 36_000},
        "social_security_retirement": {"2026": 50.02},
        "other_medical_expenses": {"2026": 12_415.01},
    }
    sim_pa_only = Simulation(
        situation={
            "people": {"pa": pa_person},
            "households": {"h_pa": {"members": ["pa"], "state_code": {"2026": "PA"}}},
        }
    )
    sim_pa_and_il = Simulation(
        situation={
            "people": {"pa": pa_person, **il_people},
            "marital_units": {
                "m_pa": {"members": ["pa"]},
                "m1": {"members": ["parent"]},
                "m2": {"members": ["child"]},
            },
            "tax_units": {
                "tu_pa": {"members": ["pa"]},
                "tu_il": {"members": ["parent", "child"]},
            },
            "families": {
                "f_pa": {"members": ["pa"]},
                "f_il": {"members": ["parent", "child"]},
            },
            "spm_units": {
                "s_pa": {"members": ["pa"]},
                "s_il": {"members": ["parent", "child"]},
            },
            "households": {
                "h_pa": {"members": ["pa"], "state_code": {"2026": "PA"}},
                "h_il": {
                    "members": ["parent", "child"],
                    "state_code": {"2026": "IL"},
                },
            },
        }
    )
    assert (
        bool(sim_pa_only.calculate("is_medically_needy_for_medicaid", "2026-01")[0])
        is True
    )
    assert (
        bool(sim_pa_and_il.calculate("is_medically_needy_for_medicaid", "2026-01")[0])
        is True
    )
    assert sim_pa_only.calculate(
        "medicaid_medically_needy_ssi_countable_income_monthly", "2026-01"
    )[0] == pytest.approx(
        sim_pa_and_il.calculate(
            "medicaid_medically_needy_ssi_countable_income_monthly", "2026-01"
        )[0],
        abs=0.0,
    )
