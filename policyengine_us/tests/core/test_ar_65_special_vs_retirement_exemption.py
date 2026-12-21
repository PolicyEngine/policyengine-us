import numpy as np
import pytest

from policyengine_us import CountryTaxBenefitSystem, Simulation

_BASE_TBS = None


def _get_tbs():
    global _BASE_TBS
    if _BASE_TBS is None:
        _BASE_TBS = CountryTaxBenefitSystem()
    return _BASE_TBS


def test_ar_65_special_vs_retirement_exemption_multi_unit_and_nested_branch():
    tbs = _get_tbs()
    situation = {
        "people": {
            "h0": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 400},
            },
            "s0": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 400},
            },
            "h1": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 5_000},
            },
            "s1": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 5_000},
            },
            "h2": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 400},
            },
            "s2": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 5_000},
            },
            "ca": {
                "age": {2025: 66},
                "employment_income": {2025: 50_000},
                "taxable_pension_income": {2025: 400},
            },
        },
        "tax_units": {
            "tu0": {"members": ["h0", "s0"]},
            "tu1": {"members": ["h1", "s1"]},
            "tu2": {"members": ["h2", "s2"]},
            "tu3": {"members": ["ca"]},
        },
        "households": {
            "hh0": {"members": ["h0", "s0"], "state_code": {2025: "AR"}},
            "hh1": {"members": ["h1", "s1"], "state_code": {2025: "AR"}},
            "hh2": {"members": ["h2", "s2"], "state_code": {2025: "AR"}},
            "hh3": {"members": ["ca"], "state_code": {2025: "CA"}},
        },
    }
    sim = Simulation(tax_benefit_system=tbs, situation=situation)
    assert list(
        sim.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False, True, True, False, True, False]
    assert sim.calculate("ar_personal_credits_base", 2025) == pytest.approx(
        [138.0, 98.0, 118.0, 0.0]
    )

    # Nested caller branch must optimize cleanly across repeated set_input
    # mutations on the same branch and leave the parent simulation intact.
    branch = sim.get_branch("caller_branch")
    branch.set_input(
        "taxable_pension_income",
        2025,
        np.array([5_000, 5_000, 400, 400, 400, 5_000, 400], dtype=np.float32),
    )
    assert list(
        branch.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [True, True, False, False, False, True, False]
    assert branch.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_231.0)

    # Second mutation on the same caller branch must not reuse stale comparison
    # branches from the first calculation.
    branch.set_input(
        "taxable_pension_income",
        2025,
        np.array([400, 400, 5_000, 5_000, 400, 5_000, 400], dtype=np.float32),
    )
    assert list(
        branch.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False, True, True, False, True, False]
    assert branch.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_222.0)

    assert list(
        sim.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False, True, True, False, True, False]


def test_ar_65_special_federal_salt_invariance_and_overrides():
    tbs = _get_tbs()
    base_sit = {
        "people": {
            "head": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 400},
            },
            "spouse": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 400},
            },
        },
        "tax_units": {"tu": {"members": ["head", "spouse"]}},
        "households": {
            "hh": {"members": ["head", "spouse"], "state_code": {2025: "AR"}}
        },
    }
    # Calculating federal income_tax first (SALT uses estimated withholding,
    # not final state liability) must leave federal tax/SALT invariant to the
    # Arkansas election while state_income_tax reflects the winning election.
    sim_fed = Simulation(tax_benefit_system=tbs, situation=base_sit)
    fed_tax_opt = sim_fed.calculate("income_tax", 2025)[0]
    salt_opt = sim_fed.calculate("salt_deduction", 2025)[0]
    assert sim_fed.calculate("state_income_tax", 2025)[0] == pytest.approx(1_222.0)
    assert sim_fed.calculate("ar_personal_credits_base", 2025)[0] == pytest.approx(
        138.0
    )

    forced_sit = {
        "people": {
            "head": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 400},
                "ar_claims_retirement_or_disability_benefits_exemption_person": {
                    2025: True
                },
            },
            "spouse": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 400},
                "ar_claims_retirement_or_disability_benefits_exemption_person": {
                    2025: True
                },
            },
        },
        "tax_units": {"tu": {"members": ["head", "spouse"]}},
        "households": {
            "hh": {"members": ["head", "spouse"], "state_code": {2025: "AR"}}
        },
    }
    sim_forced = Simulation(tax_benefit_system=tbs, situation=forced_sit)
    assert sim_forced.calculate("income_tax", 2025)[0] == pytest.approx(fed_tax_opt)
    assert sim_forced.calculate("salt_deduction", 2025)[0] == pytest.approx(salt_opt)
    assert sim_forced.calculate("state_income_tax", 2025)[0] == pytest.approx(1_231.0)

    # Supplying ar_capped_retirement_or_disability_benefits_exemption_person directly
    # must not fake-waive the fixed input to also grant the 65 Special credit.
    sim_ov = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "ar_capped_retirement_or_disability_benefits_exemption_person": {
                        2025: 500
                    },
                }
            },
            "tax_units": {"tu": {"members": ["p"], "filing_status": {2025: "SINGLE"}}},
            "households": {"hh": {"members": ["p"], "state_code": {2025: "AR"}}},
        },
    )
    assert list(
        sim_ov.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [True]
    assert sim_ov.calculate("ar_personal_credits_base", 2025)[0] == pytest.approx(49.0)

    # An override on the separate-filing path must not disable optimization for
    # an unmarried filer who cannot file separately.
    sim_unused_ov = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "taxable_pension_income": {2025: 400},
                    "ar_income_tax_before_non_refundable_credits_indiv": {2025: 0},
                }
            },
            "tax_units": {"tu": {"members": ["p"], "filing_status": {2025: "SINGLE"}}},
            "households": {"hh": {"members": ["p"], "state_code": {2025: "AR"}}},
        },
    )
    assert list(
        sim_unused_ov.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False]
    assert sim_unused_ov.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_381.0)


def test_ar_low_income_table_excludes_retirement_exemption_claimants():
    tbs = _get_tbs()
    # A.C.A. § 26-51-301(h) / AR1000F Line 26: claiming a retirement exemption
    # disqualifies the Low Income Tax Tables. Waiving both small pensions lets
    # the couple use the Low Income Tax Table and pay $88 instead of regular tax.
    sit = {
        "people": {
            "head": {
                "age": {2025: 66},
                "employment_income": {2025: 26_300},
                "taxable_pension_income": {2025: 100},
            },
            "spouse": {
                "age": {2025: 66},
                "taxable_pension_income": {2025: 500},
            },
        },
        "tax_units": {"tu": {"members": ["head", "spouse"]}},
        "households": {
            "hh": {"members": ["head", "spouse"], "state_code": {2025: "AR"}}
        },
    }
    sim = Simulation(tax_benefit_system=tbs, situation=sit)
    assert list(
        sim.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False]
    assert bool(sim.calculate("ar_uses_low_income_tax_tables", 2025)[0]) is True
    assert sim.calculate("ar_income_tax", 2025)[0] == pytest.approx(88.0)

    # Forcing spouse to retain the $500 exemption disqualifies the Low Income
    # Tax Table completely.
    sim_claim = sim.get_branch("force_spouse_claim")
    sim_claim.set_input(
        "ar_claims_retirement_or_disability_benefits_exemption_person",
        2025,
        np.array([False, True]),
    )
    assert bool(sim_claim.calculate("ar_uses_low_income_tax_tables", 2025)[0]) is False
    assert np.all(np.isinf(sim_claim.calculate("ar_low_income_tax_joint", 2025)))
    assert sim_claim.calculate("ar_income_tax", 2025)[0] > 88.0


def test_ar_ret_opt_ancestor_branch_collision():
    tbs = _get_tbs()
    sit = {
        "people": {
            "p": {
                "age": {2025: 66},
                "employment_income": {2025: 50_000},
                "taxable_pension_income": {2025: 5_000},
            }
        },
        "tax_units": {"tu": {"members": ["p"], "filing_status": {2025: "SINGLE"}}},
        "households": {"hh": {"members": ["p"], "state_code": {2025: "AR"}}},
    }
    sim = Simulation(tax_benefit_system=tbs, situation=sit)
    outer = sim.get_branch("__ar_ret_opt_flip_head")
    outer.set_input("taxable_pension_income", 2025, [5_000])
    inner = outer.get_branch("caller")
    inner.set_input("taxable_pension_income", 2025, [400])
    assert list(
        inner.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False]
    assert inner.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_381.0)


def test_ar_r8_regressions_overrides_and_swap_invariance():
    """Verify R7/R8 fixes: equal pension/mil-pay AGI, ar_agi_indiv, ar_taxable_income_joint, and head/spouse swap invariance."""
    # Equal pension ($400) and active-duty military pay ($400) with supplied AGI=$50,400:
    # must prefer waiving retirement exemption while retaining military exclusion.
    sim_eq = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "taxable_pension_income": {2025: 400},
                    "military_service_income": {2025: 400},
                    "ar_agi_joint": {2025: 50_400},
                }
            },
            "tax_units": {"t": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "AR"}}},
        }
    )
    assert list(
        sim_eq.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False]
    assert list(
        sim_eq.calculate("ar_claims_military_service_income_exemption", 2025)
    ) == [True]

    # Supplying calculated ar_agi_indiv or ar_taxable_income_joint does not block
    # joint Low Income Tax Table retirement waiver.
    for var_name, vals in [
        ("ar_agi_indiv", [26_400, 0]),
        ("ar_taxable_income_joint", [21_460, 0]),
    ]:
        sim_ov = Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {2025: 40},
                        "employment_income": {2025: 26_300},
                        "taxable_pension_income": {2025: 100},
                        var_name: {2025: vals[0]},
                    },
                    "b": {"age": {2025: 38}, var_name: {2025: vals[1]}},
                },
                "tax_units": {"t": {"members": ["a", "b"]}},
                "households": {
                    "h": {"members": ["a", "b"], "state_code": {2025: "AR"}}
                },
            }
        )
        assert sim_ov.calculate("ar_income_tax", 2025)[0] == pytest.approx(76.0)

    # Head/spouse swap invariance on tied single-waiver elections:
    # couple with $49,950 wages and $400 pensions each, ages 67/66, supplied
    # ar_personal_credits_base=118 ($58 joint + $40 aged + $20 1x 65 Special ->
    # exactly 1 spouse must waive; tie-breaker must be head/spouse-label-independent).
    def run_swap(swapped: bool):
        s = Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {2025: 67},
                        "employment_income": {2025: 49_950},
                        "taxable_pension_income": {2025: 400},
                        "is_tax_unit_head": {2025: not swapped},
                        "is_tax_unit_spouse": {2025: swapped},
                    },
                    "b": {
                        "age": {2025: 66},
                        "taxable_pension_income": {2025: 400},
                        "is_tax_unit_head": {2025: swapped},
                        "is_tax_unit_spouse": {2025: not swapped},
                    },
                },
                "tax_units": {
                    "t": {
                        "members": ["a", "b"],
                        "ar_personal_credits_base": {2025: 118},
                    }
                },
                "households": {
                    "h": {"members": ["a", "b"], "state_code": {2025: "AR"}}
                },
            }
        )
        return (
            s.calculate("is_tax_unit_head", 2025),
            s.calculate("ar_agi_indiv", 2025),
            s.calculate("ar_income_tax", 2025)[0],
        )

    head0, agi0, tax0 = run_swap(False)
    head1, agi1, tax1 = run_swap(True)
    assert list(head0) == [True, False]
    assert list(head1) == [False, True]
    np.testing.assert_allclose(agi0, agi1, atol=0.01)
    assert tax0 == pytest.approx(tax1)


def test_lumped_joint_agi_fallback_is_head_spouse_swap_invariant():
    """Swapping head/spouse role flags with lumped ar_agi_joint keeps individual AGI invariant."""

    def _run(head_flags):
        sit = {
            "people": {
                "a": {
                    "age": {2025: 66},
                    "employment_income": {2025: 49_784},
                    "taxable_pension_income": {2025: 400},
                    "ar_agi_joint": {2025: 51_184},
                    "is_tax_unit_head": {2025: head_flags[0]},
                    "is_tax_unit_spouse": {2025: not head_flags[0]},
                },
                "b": {
                    "age": {2025: 58},
                    "employment_income": {2025: 1_000},
                    "taxable_pension_income": {2025: 400},
                    "ar_agi_joint": {2025: 0},
                    "is_tax_unit_head": {2025: head_flags[1]},
                    "is_tax_unit_spouse": {2025: not head_flags[1]},
                },
            },
            "tax_units": {"t": {"members": ["a", "b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {2025: "AR"}}},
        }
        sim = Simulation(situation=sit)
        return (
            sim.calculate("ar_agi_indiv", 2025),
            float(sim.calculate("ar_income_tax", 2025)[0]),
        )

    agi0, tax0 = _run((True, False))
    agi1, tax1 = _run((False, True))
    np.testing.assert_allclose(agi0, agi1, atol=0.01)
    assert tax0 == pytest.approx(tax1)
