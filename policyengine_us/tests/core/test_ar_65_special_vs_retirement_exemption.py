import numpy as np
import pytest

from policyengine_us import CountryTaxBenefitSystem, Simulation


def test_ar_65_special_vs_retirement_exemption_multi_unit_and_nested_branch():
    tbs = CountryTaxBenefitSystem()
    situation = {
        "people": {
            "h0": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 581},
            },
            "s0": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 581},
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
                "taxable_pension_income": {2025: 581},
            },
            "s2": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 5_000},
            },
            "ca": {
                "age": {2025: 66},
                "employment_income": {2025: 50_000},
                "taxable_pension_income": {2025: 500},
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
        [174.0, 116.0, 145.0, 0.0]
    )

    # Nested caller branch must optimize cleanly across repeated set_input
    # mutations on the same branch and leave the parent simulation intact.
    branch = sim.get_branch("caller_branch")
    branch.set_input(
        "taxable_pension_income",
        2025,
        np.array([5_000, 5_000, 581, 581, 581, 5_000, 500], dtype=np.float32),
    )
    assert list(
        branch.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [True, True, False, False, False, True, False]
    assert branch.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_213.0)

    # Second mutation on the same caller branch must not reuse stale comparison
    # branches from the first calculation.
    branch.set_input(
        "taxable_pension_income",
        2025,
        np.array([581, 581, 5_000, 5_000, 581, 5_000, 500], dtype=np.float32),
    )
    assert list(
        branch.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False, True, True, False, True, False]
    assert branch.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_202.0)

    assert list(
        sim.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False, True, True, False, True, False]


def test_ar_65_special_federal_salt_invariance_and_overrides():
    tbs = CountryTaxBenefitSystem()
    base_sit = {
        "people": {
            "head": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 581},
            },
            "spouse": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 581},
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
    assert sim_fed.calculate("state_income_tax", 2025)[0] == pytest.approx(1_202.0)
    assert sim_fed.calculate("ar_personal_credits_base", 2025)[0] == pytest.approx(
        174.0
    )

    forced_sit = {
        "people": {
            "head": {
                "age": {2025: 65},
                "employment_income": {2025: 49_784},
                "taxable_pension_income": {2025: 581},
                "ar_claims_retirement_or_disability_benefits_exemption_person": {
                    2025: True
                },
            },
            "spouse": {
                "age": {2025: 67},
                "taxable_pension_income": {2025: 581},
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
    assert sim_forced.calculate("state_income_tax", 2025)[0] == pytest.approx(1_213.0)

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
    assert sim_ov.calculate("ar_personal_credits_base", 2025)[0] == pytest.approx(58.0)

    # An override on the separate-filing path must not disable optimization for
    # an unmarried filer who cannot file separately.
    sim_unused_ov = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "taxable_pension_income": {2025: 500},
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
    assert sim_unused_ov.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_367.0)


def test_ar_low_income_table_excludes_retirement_exemption_claimants():
    tbs = CountryTaxBenefitSystem()
    # A.C.A. § 26-51-301(h) / AR1000F Line 26: claiming a retirement exemption
    # disqualifies the Low Income Tax Tables. Waiving both small pensions lets
    # the couple use the Low Income Tax Table and pay $52 instead of regular tax.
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
    assert sim.calculate("ar_income_tax", 2025)[0] == pytest.approx(52.0)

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
    assert sim_claim.calculate("ar_income_tax", 2025)[0] > 52.0


def test_ar_65_special_r2_regressions():
    tbs = CountryTaxBenefitSystem()

    # 1. Waiving exemption chooses regular table over low-income table when the
    # $120 Additional Tax Credit makes regular table cheaper ($202 vs $246 vs $227).
    sit1 = {
        "people": {
            "head": {
                "age": {2025: 66},
                "employment_income": {2025: 27_900},
                "taxable_pension_income": {2025: 100},
            },
            "spouse": {"age": {2025: 66}},
        },
        "tax_units": {"tu": {"members": ["head", "spouse"]}},
        "households": {
            "hh": {"members": ["head", "spouse"], "state_code": {2025: "AR"}}
        },
    }
    sim1 = Simulation(tax_benefit_system=tbs, situation=sit1)
    assert list(
        sim1.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False]
    assert bool(sim1.calculate("ar_uses_low_income_tax_tables", 2025)[0]) is False
    assert sim1.calculate("ar_income_tax", 2025)[0] == pytest.approx(202.0)

    # 2. A.C.A. § 26-51-301(g): exempt Social Security counts toward the $29,000
    # low-income table cutoff, so couple keeps both exemptions under regular table ($90).
    sit2 = {
        "people": {
            "head": {
                "age": {2025: 66},
                "employment_income": {2025: 23_000},
                "taxable_pension_income": {2025: 2_000},
                "social_security": {2025: 15_000},
            },
            "spouse": {
                "age": {2025: 66},
                "taxable_pension_income": {2025: 1_500},
            },
        },
        "tax_units": {"tu": {"members": ["head", "spouse"]}},
        "households": {
            "hh": {"members": ["head", "spouse"], "state_code": {2025: "AR"}}
        },
    }
    sim2 = Simulation(tax_benefit_system=tbs, situation=sit2)
    assert list(
        sim2.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [True, True]
    assert bool(sim2.calculate("ar_uses_low_income_tax_tables", 2025)[0]) is False
    assert sim2.calculate("ar_income_tax", 2025)[0] == pytest.approx(90.0)

    # 3. Unused separate-filing override must not block optimization for a couple
    # with a negative-income spouse (who must file jointly per Box 4).
    sit3 = {
        "people": {
            "head": {
                "age": {2025: 66},
                "employment_income": {2025: 50_000},
                "taxable_pension_income": {2025: 500},
                "ar_income_tax_before_non_refundable_credits_indiv": {2025: 0},
            },
            "spouse": {
                "age": {2025: 66},
                "self_employment_income": {2025: -1_000},
                "ar_income_tax_before_non_refundable_credits_indiv": {2025: 0},
            },
        },
        "tax_units": {"tu": {"members": ["head", "spouse"]}},
        "households": {
            "hh": {"members": ["head", "spouse"], "state_code": {2025: "AR"}}
        },
    }
    sim3 = Simulation(tax_benefit_system=tbs, situation=sit3)
    assert list(
        sim3.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False]
    assert sim3.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_143.0)

    # 4. Fixed ar_personal_credits_base does not block younger low-income filers
    # from waiving pension exemption to use the Low Income Tax Tables ($0 tax).
    sit4 = {
        "people": {
            "head": {
                "age": {2025: 63},
                "employment_income": {2025: 23_000},
                "taxable_pension_income": {2025: 100},
            },
            "spouse": {"age": {2025: 62}},
        },
        "tax_units": {
            "tu": {
                "members": ["head", "spouse"],
                "ar_personal_credits_base": {2025: 58},
            }
        },
        "households": {
            "hh": {"members": ["head", "spouse"], "state_code": {2025: "AR"}}
        },
    }
    sim4 = Simulation(tax_benefit_system=tbs, situation=sit4)
    assert list(
        sim4.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False]
    assert sim4.calculate("ar_income_tax", 2025)[0] == pytest.approx(0.0)

    # 5. Explicit 2018-2022 claims_exemption=True honors civilian exemption ($1,000)
    # rather than silently substituting the larger military exemption ($5,000).
    sit5 = {
        "people": {
            "p": {
                "age": {2022: 66},
                "employment_income": {2022: 50_000},
                "military_retirement_pay": {2022: 5_000},
                "taxable_pension_income": {2022: 1_000},
                "ar_claims_retirement_or_disability_benefits_exemption_person": {
                    2022: True
                },
            }
        },
        "tax_units": {"tu": {"members": ["p"], "filing_status": {2022: "SINGLE"}}},
        "households": {"hh": {"members": ["p"], "state_code": {2022: "AR"}}},
    }
    sim5 = Simulation(tax_benefit_system=tbs, situation=sit5)
    assert sim5.calculate(
        "ar_capped_retirement_or_disability_benefits_exemption_person", 2022
    )[0] == pytest.approx(1_000.0)
    assert sim5.calculate("ar_income_tax", 2022)[0] == pytest.approx(1_748.0)

    # 6. Caller-owned branch named "ar_ret_exemption_keep_both" never collides
    # with comparison branches regardless of calculation order.
    sit6 = {
        "people": {
            "p": {
                "age": {2025: 66},
                "employment_income": {2025: 50_000},
                "taxable_pension_income": {2025: 500},
            }
        },
        "tax_units": {"tu": {"members": ["p"], "filing_status": {2025: "SINGLE"}}},
        "households": {"hh": {"members": ["p"], "state_code": {2025: "AR"}}},
    }
    sim6a = Simulation(tax_benefit_system=tbs, situation=sit6)
    b6a = sim6a.get_branch("ar_ret_exemption_keep_both")
    assert list(
        b6a.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False]
    assert b6a.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_367.0)

    sim6b = Simulation(tax_benefit_system=tbs, situation=sit6)
    b6b = sim6b.get_branch("ar_ret_exemption_keep_both")
    assert b6b.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_367.0)


def test_ar_r4_all_source_military_credit_overrides_and_ancestor_branch():
    """Verify R3/R4 edge cases: all-source capital gains & railroad benefits,
    active-duty military exclusion, fixed additional credit override, negative
    income after exemptions with unused separate overrides, infinite low-income
    override, pre-2015 table lookup, and ancestor branch collision."""
    tbs = CountryTaxBenefitSystem()

    # 1. Pre-2015 table comparison skips additional credit / ar_agi_joint.
    s_2014 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p": {
                    "ar_taxable_income_joint": {2014: 28_050},
                    "ar_low_income_tax_joint": {2014: 100_000},
                }
            },
            "tax_units": {"tu": {"members": ["p"]}},
            "households": {"hh": {"members": ["p"], "state_code": {2014: "AR"}}},
        },
    )
    assert s_2014.calculate("ar_income_tax_before_non_refundable_credits_joint", 2014)[
        0
    ] == pytest.approx(1_089.0, abs=0.5)

    # 2. All-source income includes exempt LT capital gains and railroad benefits.
    s_cg = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 66},
                    "employment_income": {2025: 17_000},
                    "long_term_capital_gains": {2025: 12_000},
                    "taxable_pension_income": {2025: 2_000},
                },
                "p2": {"age": {2025: 66}, "taxable_pension_income": {2025: 1_500}},
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2025: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_cg.calculate("ar_income_tax", 2025)[0] == pytest.approx(90.0, abs=1.0)

    s_rr = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 66},
                    "employment_income": {2025: 23_000},
                    "railroad_benefits": {2025: 15_000},
                },
                "p2": {"age": {2025: 66}},
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2025: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert np.all(np.isinf(s_rr.calculate("ar_low_income_tax_joint", 2025)))

    # 3. Active-duty military_service_income prohibits Low Income Tax Tables.
    s_mil = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 40},
                    "employment_income": {2025: 26_300},
                    "military_service_income": {2025: 1_000},
                    "taxable_pension_income": {2025: 100},
                },
                "p2": {"age": {2025: 38}},
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2025: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_mil.calculate("ar_income_tax", 2025)[0] == pytest.approx(260.0, abs=1.0)

    # 4. Fixed zero additional credit override preserves low-income table ($246).
    s_cred = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {"age": {2025: 66}, "employment_income": {2025: 28_000}},
                "p2": {"age": {2025: 66}},
            },
            "tax_units": {
                "tu": {
                    "members": ["p1", "p2"],
                    "filing_status": {2025: "JOINT"},
                    "ar_additional_tax_credit_for_qualified_individuals_potential": {
                        2025: 0
                    },
                }
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_cred.calculate("ar_income_tax", 2025)[0] == pytest.approx(246.0, abs=1.0)

    # 5. Negative income after exemptions (military retirement + loss) ignores
    # unused separate-filing overrides and preserves joint optimization ($1,143).
    s_neg = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "taxable_pension_income": {2025: 500},
                    "ar_agi_indiv": {2025: 50_500},
                },
                "p2": {
                    "age": {2025: 66},
                    "partnership_s_corp_income": {2025: -1_000},
                    "military_retirement_income": {2025: 6_000},
                    "ar_agi_indiv": {2025: -1_000},
                },
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2025: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_neg.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_143.0, abs=1.0)

    # 6. Infinite ar_low_income_tax_joint preserves regular-table optimization ($1,367).
    s_inf = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "taxable_pension_income": {2025: 500},
                    "ar_low_income_tax_joint": {2025: float("inf")},
                }
            },
            "tax_units": {"tu": {"members": ["p"], "filing_status": {2025: "SINGLE"}}},
            "households": {"hh": {"members": ["p"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_inf.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_367.0, abs=1.0)

    # 7. Ancestor branch named "__ar_ret_opt_waive_head" never collides with optimizer.
    s_anc = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "taxable_pension_income": {2025: 5_000},
                }
            },
            "tax_units": {"tu": {"members": ["p"], "filing_status": {2025: "SINGLE"}}},
            "households": {"hh": {"members": ["p"], "state_code": {2025: "AR"}}},
        },
    )
    outer = s_anc.get_branch("__ar_ret_opt_waive_head")
    outer.set_input("taxable_pension_income", 2025, [5_000])
    inner = outer.get_branch("caller")
    inner.set_input("taxable_pension_income", 2025, [500])
    assert inner.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_367.0, abs=1.0)


def test_ar_r4_exempt_income_military_waiver_overrides_and_inflation_relief():
    tbs = CountryTaxBenefitSystem()

    # 1. Child support counts toward all-source Low Income Tax Table eligibility ($231).
    s_cs = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 40},
                    "employment_income": {2025: 26_300},
                    "taxable_pension_income": {2025: 100},
                    "child_support_received": {2025: 4_000},
                },
                "p2": {"age": {2025: 38}},
                "dep": {"age": {2025: 10}, "is_tax_unit_dependent": {2025: True}},
            },
            "tax_units": {
                "tu": {
                    "members": ["p1", "p2", "dep"],
                    "filing_status": {2025: "JOINT"},
                }
            },
            "households": {
                "hh": {
                    "members": ["p1", "p2", "dep"],
                    "state_code": {2025: "AR"},
                }
            },
        },
    )
    assert s_cs.calculate("ar_income_tax", 2025)[0] == pytest.approx(231.0, abs=1.0)

    # 2. 2021 exempt unemployment compensation counts toward all-source limit ($277).
    s_ui = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2021: 40},
                    "employment_income": {2021: 21_500},
                    "taxable_pension_income": {2021: 100},
                    "unemployment_compensation": {2021: 10_000},
                },
                "p2": {"age": {2021: 38}},
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2021: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2021: "AR"}}},
        },
    )
    assert s_ui.calculate("ar_income_tax", 2021)[0] == pytest.approx(277.0, abs=1.0)

    # 3. Supplying ar_agi_joint: 24_000 still adds back exempt LTCG ($182).
    s_agi = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 40},
                    "employment_income": {2025: 18_000},
                    "long_term_capital_gains": {2025: 12_000},
                    "ar_agi_joint": {2025: 24_000},
                },
                "p2": {"age": {2025: 38}},
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2025: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_agi.calculate("ar_income_tax", 2025)[0] == pytest.approx(182.0, abs=1.0)

    # 4. Active-duty military pay ($100) can be waived along with pension ($100) -> $26,500 AGI, $86 tax.
    s_mil = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 40},
                    "employment_income": {2025: 26_300},
                    "taxable_pension_income": {2025: 100},
                    "military_service_income": {2025: 100},
                },
                "p2": {"age": {2025: 38}},
            },
            "tax_units": {
                "tu": {
                    "members": ["p1", "p2"],
                    "filing_status": {2025: "JOINT"},
                }
            },
            "households": {
                "hh": {
                    "members": ["p1", "p2"],
                    "state_code": {2025: "AR"},
                }
            },
        },
    )
    assert s_mil.calculate("ar_agi_joint", 2025).sum() == pytest.approx(
        26_500.0, abs=1.0
    )
    assert s_mil.calculate("ar_income_tax", 2025)[0] == pytest.approx(86.0, abs=1.0)

    # 5. Fixed additional credit potential=0 does not distort filing choice or retirement waiver ($308).
    s_fc = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 66},
                    "employment_income": {2025: 28_500},
                    "taxable_pension_income": {2025: 100},
                },
                "p2": {"age": {2025: 66}},
            },
            "tax_units": {
                "tu": {
                    "members": ["p1", "p2"],
                    "filing_status": {2025: "JOINT"},
                    "ar_additional_tax_credit_for_qualified_individuals_potential": {
                        2025: 0
                    },
                }
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_fc.calculate("ar_income_tax", 2025)[0] == pytest.approx(308.0, abs=1.0)

    # 6. Fixed ar_non_refundable_credits or ar_net_taxable_income_joint preserves low-income table ($246).
    for override_tu, override_p1, override_p2 in (
        ({"ar_non_refundable_credits": {2025: 174}}, {}, {}),
        (
            {},
            {"ar_net_taxable_income_joint": {2025: 28_000}},
            {"ar_net_taxable_income_joint": {2025: 0}},
        ),
    ):
        s_ov = Simulation(
            tax_benefit_system=tbs,
            situation={
                "people": {
                    "p1": {
                        "age": {2025: 66},
                        "employment_income": {2025: 28_000},
                        **override_p1,
                    },
                    "p2": {"age": {2025: 66}, **override_p2},
                },
                "tax_units": {
                    "tu": {
                        "members": ["p1", "p2"],
                        "filing_status": {2025: "JOINT"},
                        **override_tu,
                    }
                },
                "households": {
                    "hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}
                },
            },
        )
        assert s_ov.calculate("ar_income_tax", 2025)[0] == pytest.approx(246.0, abs=1.0)

    # 7. Spouse zero allocation with head inf ar_low_income_tax_joint preserves optimization ($1,182).
    s_inf2 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 66},
                    "employment_income": {2025: 50_000},
                    "taxable_pension_income": {2025: 500},
                    "ar_low_income_tax_joint": {2025: float("inf")},
                },
                "p2": {"age": {2025: 66}, "ar_low_income_tax_joint": {2025: 0}},
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2025: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2025: "AR"}}},
        },
    )
    assert s_inf2.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_182.0, abs=1.0)

    # 8. 2023 inflation relief credit differences steer joint filing with retirement waiver ($3,976).
    s_ir = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "p1": {
                    "age": {2023: 66},
                    "employment_income": {2023: 99_600},
                    "taxable_pension_income": {2023: 500},
                },
                "p2": {
                    "age": {2023: 66},
                    "employment_income": {2023: 2_500},
                },
            },
            "tax_units": {
                "tu": {"members": ["p1", "p2"], "filing_status": {2023: "JOINT"}}
            },
            "households": {"hh": {"members": ["p1", "p2"], "state_code": {2023: "AR"}}},
        },
    )
    assert s_ir.calculate("ar_files_separately", 2023)[0] == False
    assert s_ir.calculate("ar_income_tax", 2023)[0] == pytest.approx(3_976.0, abs=1.0)
