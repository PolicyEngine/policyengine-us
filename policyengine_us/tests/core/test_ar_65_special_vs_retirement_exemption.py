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
                "ssi": {2025: 0},
            },
            "spouse": {
                "age": {2025: 66},
                "taxable_pension_income": {2025: 500},
                "ssi": {2025: 0},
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


def test_ar_tied_single_waiver_head_spouse_swap_invariance():
    """Head/spouse swap invariance on tied single-waiver elections."""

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


def test_ar_dep_care_override_per_unit_and_errstate_safe_optimizers():
    """Verify per-unit dependent-care fallback and inf-safe optimizer tie-breaks."""
    tbs = _get_tbs()
    multi = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "a": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "taxable_dependent_care_benefits": {2025: 2_000},
                },
                "b": {
                    "age": {2025: 40},
                    "employment_income": {2025: 50_000},
                    "dependent_care_employer_benefits": {2025: 100},
                },
            },
            "tax_units": {"ta": {"members": ["a"]}, "tb": {"members": ["b"]}},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "AR"}},
                "hb": {"members": ["b"], "state_code": {2025: "AR"}},
            },
        },
    )
    assert multi.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_483.0)

    with np.errstate(invalid="raise"):
        for ret_var in ("taxable_pension_income", "military_retirement_income"):
            sim = Simulation(
                tax_benefit_system=tbs,
                situation={
                    "people": {
                        "head": {
                            "age": {2025: 67},
                            "ar_agi_indiv": {2025: 40_400},
                            ret_var: {2025: 400},
                        },
                        "spouse": {
                            "age": {2025: 66},
                            "ar_agi_indiv": {2025: 40_400},
                            ret_var: {2025: 400},
                        },
                    },
                    "tax_units": {"tu": {"members": ["head", "spouse"]}},
                    "households": {
                        "hh": {
                            "members": ["head", "spouse"],
                            "state_code": {2025: "AR"},
                        }
                    },
                },
            )
            sim.calculate("ar_income_tax", 2025)


def test_r15_replays_rounding_and_childcare_earnings():
    """Verify R15 replay, rounding, military-waiver, and childcare-earnings invariants."""
    tbs = _get_tbs()

    def _sim(sit):
        return Simulation(tax_benefit_system=tbs, situation=sit)

    def _couple(
        year=2025,
        h_age=40,
        s_age=38,
        h_extra=None,
        s_extra=None,
        tu_extra=None,
        child=None,
        spm_extra=None,
    ):
        people = {
            "head": {"age": {year: h_age}},
            "spouse": {"age": {year: s_age}},
        }
        for k, v in (h_extra or {}).items():
            people["head"][k] = {year: v}
        for k, v in (s_extra or {}).items():
            people["spouse"][k] = {year: v}
        members = ["head", "spouse"]
        if child is not None:
            people["child"] = {k: {year: v} for k, v in child.items()}
            members.append("child")
        tu = {"members": members}
        for k, v in (tu_extra or {}).items():
            tu[k] = {year: v}
        spm = {"members": members}
        for k, v in (spm_extra or {}).items():
            spm[k] = {year: v}
        return _sim(
            {
                "people": people,
                "households": {"hh": {"members": members, "state_code": {year: "AR"}}},
                "tax_units": {"tu": tu},
                "spm_units": {"spm": spm},
                "marital_units": {"mu": {"members": ["head", "spouse"]}},
            }
        )

    def _single(year=2025, age=40, p_extra=None):
        p = {"age": {year: age}}
        for k, v in (p_extra or {}).items():
            p[k] = {year: v}
        return _sim(
            {
                "people": {"head": p},
                "households": {"hh": {"members": ["head"], "state_code": {year: "AR"}}},
                "tax_units": {"tu": {"members": ["head"]}},
            }
        )

    # Capital-gain netting replay preserves separate filing
    s_cg = _couple(
        h_extra={"employment_income": 40_000, "long_term_capital_gains": 2_000},
        s_extra={"employment_income": 40_000, "long_term_capital_gains": -1_000},
    )
    gi_j = s_cg.calculate("ar_gross_income_joint", 2025)
    nti_j = s_cg.calculate("ar_net_taxable_income_joint", 2025)
    assert s_cg.calculate("ar_income_tax", 2025)[0] == pytest.approx(2_030.0)
    assert _couple(
        h_extra={
            "employment_income": 40_000,
            "long_term_capital_gains": 2_000,
            "ar_gross_income_joint": float(gi_j[0]),
        },
        s_extra={
            "employment_income": 40_000,
            "long_term_capital_gains": -1_000,
            "ar_gross_income_joint": float(gi_j[1]),
        },
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(2_030.0)
    assert _couple(
        h_extra={
            "employment_income": 40_000,
            "long_term_capital_gains": 2_000,
            "ar_net_taxable_income_joint": float(nti_j[0]),
        },
        s_extra={
            "employment_income": 40_000,
            "long_term_capital_gains": -1_000,
            "ar_net_taxable_income_joint": float(nti_j[1]),
        },
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(2_030.0)

    # Dual AGI replay with fixed separate filing preserves both 65 Special waivers
    assert _couple(
        h_age=66,
        s_age=66,
        h_extra={
            "employment_income": 40_000,
            "taxable_pension_income": 400,
            "ar_agi_joint": 40_400,
            "ar_agi_indiv": 40_400,
        },
        s_extra={
            "employment_income": 40_000,
            "taxable_pension_income": 400,
            "ar_agi_joint": 40_400,
            "ar_agi_indiv": 40_400,
        },
        tu_extra={"ar_files_separately": True},
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(1_982.0)

    # Fixed separate filing avoids negative-total-income dual military election
    assert list(
        _couple(
            h_extra={"employment_income": 230_000, "military_service_income": 1_000},
            s_extra={
                "military_service_income": 1_000,
                "partnership_s_corp_income": -500,
            },
            tu_extra={"ar_files_separately": True},
        ).calculate("ar_claims_military_service_income_exemption", 2025)
    ) == [True, False]

    # Civilian-only exemption replay under Act 358 and pre-2018 shared waiver
    s_civ = _couple(
        h_age=50,
        s_age=48,
        h_extra={
            "employment_income": 230_000,
            "charitable_cash_donations": 10_000,
            "ar_exemptions": 0,
        },
        s_extra={
            "ar_military_retirement_income_person": 1_000,
            "taxable_pension_income": 3_000,
            "partnership_s_corp_income": -1_000,
            "ar_exemptions": 3_000,
        },
    )
    assert list(
        s_civ.calculate("ar_claims_military_retirement_exemption_person", 2025)
    ) == [False, False]
    assert s_civ.calculate(
        "ar_capped_retirement_or_disability_benefits_exemption_person", 2025
    )[1] == pytest.approx(3_000.0)
    assert not bool(
        _single(
            year=2017,
            age=66,
            p_extra={
                "employment_income": 50_000,
                "ar_military_retirement_income_person": 300,
            },
        ).calculate("ar_claims_military_retirement_exemption_person", 2017)[0]
    )

    # Taxable-income replay: no double-counted waived military pay, table pricing, & exemptions
    s_mil_ti = _couple(
        h_extra={
            "employment_income": 26_300,
            "military_service_income": 100,
            "railroad_benefits": 2_600,
        }
    )
    ti_j = s_mil_ti.calculate("ar_taxable_income_joint", 2025)
    assert _couple(
        h_extra={
            "employment_income": 26_300,
            "military_service_income": 100,
            "railroad_benefits": 2_600,
            "ar_taxable_income_joint": float(ti_j[0]),
        },
        s_extra={"ar_taxable_income_joint": float(ti_j[1])},
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(76.0)
    assert _single(
        p_extra={"ar_taxable_income_joint": 13_530, "taxable_interest_income": 1}
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(28.0)
    assert _single(
        p_extra={
            "ar_taxable_income_joint": 11_530,
            "taxable_pension_income": 3_000,
            "ar_claims_retirement_or_disability_benefits_exemption_person": True,
            "taxable_interest_income": 1,
            "railroad_benefits": 15_000,
        }
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(34.0)

    # Whole-dollar half-up rounding on low-income tables and additional tax credit
    assert _couple(
        h_extra={"employment_income": 24_695.50, "railroad_benefits": 18_000}
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(206.0)
    assert _couple(
        h_extra={
            "employment_income": 29_000.50,
            "traditional_401k_contributions": 2_700,
        }
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(260.0)
    assert _couple(h_extra={"employment_income": 26_500.01}).calculate(
        "ar_income_tax", 2025
    )[0] == pytest.approx(86.0)

    # Waived military pay in dependent-care earnings, farm/loss replays, & pre-2021 AR CDCC
    s_mil_dc = _couple(
        h_extra={
            "employment_income": 230_000,
            "dependent_care_employer_benefits": 1_000,
        },
        s_extra={"military_service_income": 1_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    s_wages_dc = _couple(
        h_extra={
            "employment_income": 230_000,
            "dependent_care_employer_benefits": 1_000,
        },
        s_extra={"employment_income": 1_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    assert s_mil_dc.calculate(
        "ar_taxable_dependent_care_benefits", 2025
    ).sum() == pytest.approx(0.0)
    assert s_mil_dc.calculate("ar_income_tax", 2025)[0] == pytest.approx(
        s_wages_dc.calculate("ar_income_tax", 2025)[0]
    )

    s_farm_replay = _couple(
        h_extra={
            "employment_income": 100_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"farm_operations_income": 10_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    t_farm_r = float(s_farm_replay.calculate("ar_income_tax", 2025)[0])
    se_farm_r = float(s_farm_replay.calculate("spouse_earned", 2025)[0])
    assert _couple(
        h_extra={
            "employment_income": 100_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"farm_operations_income": 10_000},
        tu_extra={
            "dependent_care_assistance_qualified_expenses": 3_000,
            "spouse_earned": se_farm_r,
        },
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(t_farm_r)

    s_se_loss = _couple(
        h_extra={
            "employment_income": 100_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"employment_income": 3_000, "self_employment_income": -2_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    t_se_l = float(s_se_loss.calculate("ar_income_tax", 2025)[0])
    se_loss_val = float(s_se_loss.calculate("spouse_earned", 2025)[0])
    assert _couple(
        h_extra={
            "employment_income": 100_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"employment_income": 3_000, "self_employment_income": -2_000},
        tu_extra={
            "dependent_care_assistance_qualified_expenses": 3_000,
            "spouse_earned": se_loss_val,
        },
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(t_se_l)

    s_min_loss = _couple(
        h_extra={"employment_income": 100_000},
        s_extra={"employment_income": 3_000, "farm_operations_income": -2_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    t_min_l = float(s_min_loss.calculate("ar_income_tax", 2025)[0])
    min_val = float(s_min_loss.calculate("min_head_spouse_earned", 2025)[0])
    assert _couple(
        h_extra={"employment_income": 100_000},
        s_extra={"employment_income": 3_000, "farm_operations_income": -2_000},
        tu_extra={"min_head_spouse_earned": min_val},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    ).calculate("ar_income_tax", 2025)[0] == pytest.approx(t_min_l)

    s_farm = _couple(
        h_extra={
            "employment_income": 30_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"farm_operations_income": 10_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    s_schedc = _couple(
        h_extra={
            "employment_income": 30_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"self_employment_income": 10_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    assert s_farm.calculate("adjusted_gross_income", 2025)[0] == pytest.approx(
        s_schedc.calculate("adjusted_gross_income", 2025)[0]
    )
    assert s_farm.calculate("ar_income_tax", 2025)[0] == pytest.approx(367.0)
    assert s_farm.calculate("ar_cdcc", 2025)[0] == pytest.approx(46.0)

    s_2020_farm = _couple(
        year=2020,
        h_extra={
            "employment_income": 100_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"farm_operations_income": 10_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    s_2020_schedc = _couple(
        year=2020,
        h_extra={
            "employment_income": 100_000,
            "dependent_care_employer_benefits": 2_000,
        },
        s_extra={"self_employment_income": 10_000},
        tu_extra={"dependent_care_assistance_qualified_expenses": 3_000},
        child={"age": 5},
        spm_extra={"childcare_expenses": 3_000},
    )
    assert s_2020_farm.calculate("ar_cdcc", 2020)[0] == pytest.approx(40.0)
    assert s_2020_farm.calculate("ar_income_tax", 2020)[0] == pytest.approx(
        s_2020_schedc.calculate("ar_income_tax", 2020)[0]
    )
