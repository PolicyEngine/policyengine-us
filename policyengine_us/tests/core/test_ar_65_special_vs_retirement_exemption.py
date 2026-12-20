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

    # Nested caller branch must optimize cleanly with branch-local inputs and
    # leave the parent simulation's cached choices intact.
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
    assert list(
        sim.calculate(
            "ar_claims_retirement_or_disability_benefits_exemption_person", 2025
        )
    ) == [False, False, True, True, False, True, False]


def test_ar_65_special_federal_first_and_explicit_capped_override():
    tbs = CountryTaxBenefitSystem()
    # Calling federal income_tax first (which pulls state_income_tax -> ar_income_tax)
    # must optimize cleanly without circularity.
    sim_fed = Simulation(
        tax_benefit_system=tbs,
        situation={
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
        },
    )
    sim_fed.calculate("income_tax", 2025)
    assert sim_fed.calculate("ar_income_tax", 2025)[0] == pytest.approx(1_202.0)
    assert sim_fed.calculate("ar_personal_credits_base", 2025)[0] == pytest.approx(
        174.0
    )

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
            "tax_units": {"tu": {"members": ["p"]}},
            "households": {"hh": {"members": ["p"], "state_code": {2025: "AR"}}},
        },
    )
    assert (
        bool(
            sim_ov.calculate(
                "ar_claims_retirement_or_disability_benefits_exemption_person",
                2025,
            )[0]
        )
        is True
    )
    assert sim_ov.calculate("ar_personal_credits_base", 2025)[0] == pytest.approx(58.0)
