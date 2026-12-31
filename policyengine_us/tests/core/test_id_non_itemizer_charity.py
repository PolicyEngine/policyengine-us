import pytest
from policyengine_core.reforms import Reform

from policyengine_us import Simulation


def test_2020_and_2025_direct_non_itemizer_overrides_ignored():
    sim_2020 = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2020": 40},
                    "employment_income": {"2020": 75_000},
                    "charitable_cash_donations": {"2020": 300},
                }
            },
            "tax_units": {
                "tu": {
                    "members": ["adult"],
                    "filing_status": {"2020": "SINGLE"},
                    "charitable_deduction_for_non_itemizers": {"2020": 300},
                }
            },
            "households": {"hh": {"members": ["adult"], "state_code": {"2020": "ID"}}},
        }
    )
    assert sim_2020.calculate("id_agi", 2020)[0] == pytest.approx(74_700.0)
    assert sim_2020.calculate("id_deductions", 2020)[0] == pytest.approx(12_400.0)

    sim_2025 = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2025": 40},
                    "employment_income": {"2025": 75_000},
                }
            },
            "tax_units": {
                "tu": {
                    "members": ["adult"],
                    "filing_status": {"2025": "SINGLE"},
                    "charitable_deduction_for_non_itemizers": {"2025": 300},
                }
            },
            "households": {"hh": {"members": ["adult"], "state_code": {"2025": "ID"}}},
        }
    )
    assert sim_2025.calculate("id_deductions", 2025)[0] == pytest.approx(15_750.0)


def test_missing_head_fallback_skips_supplied_dependent_role():
    sim = Simulation(
        situation={
            "people": {
                "head": {
                    "age": {"2026": 40},
                    "is_tax_unit_head": {"2026": False},
                    "is_tax_unit_spouse": {"2026": False},
                    "tax_unit_role_input": {"2026": "HEAD"},
                },
                "spouse": {
                    "age": {"2026": 39},
                    "is_tax_unit_head": {"2026": False},
                    "is_tax_unit_spouse": {"2026": False},
                    "tax_unit_role_input": {"2026": "SPOUSE"},
                },
                "elder_dependent": {
                    "age": {"2026": 50},
                    "is_tax_unit_head": {"2026": False},
                    "is_tax_unit_spouse": {"2026": True},
                    "tax_unit_role_input": {"2026": "DEPENDENT"},
                    "charitable_cash_donations": {"2026": 1_000},
                },
            },
            "tax_units": {
                "tu": {
                    "members": ["head", "spouse", "elder_dependent"],
                    "filing_status": {"2026": "JOINT"},
                    "positive_agi": {"2026": 75_000},
                    "id_itemized_deductions": {"2026": 0},
                }
            },
            "households": {
                "hh": {
                    "members": ["head", "spouse", "elder_dependent"],
                    "state_code": {"2026": "ID"},
                }
            },
        }
    )
    assert sim.calculate("id_deductions", 2026)[0] == pytest.approx(32_200.0)


def test_missing_head_fallback_handles_input_dependent_and_neutralization():
    sim = Simulation(
        situation={
            "people": {
                "adult": {
                    "age": {"2026": 40},
                    "is_tax_unit_head": {"2026": False},
                    "employment_income": {"2026": 75_000},
                    "charitable_cash_donations": {"2026": 400},
                },
                "child": {
                    "age": {"2026": 70},
                    "is_tax_unit_head": {"2026": False},
                    "is_tax_unit_dependent": {"2026": True},
                    "charitable_cash_donations": {"2026": 600},
                },
            },
            "tax_units": {
                "tu": {
                    "members": ["adult", "child"],
                    "filing_status": {"2026": "SINGLE"},
                }
            },
            "households": {
                "hh": {
                    "members": ["adult", "child"],
                    "state_code": {"2026": "ID"},
                }
            },
        }
    )
    assert sim.calculate("id_deductions", 2026)[0] == pytest.approx(16_500.0)

    class NeutralizeCharityReform(Reform):
        def apply(self):
            self.neutralize_variable("charitable_deduction_for_non_itemizers")

    neutralized = Reform.from_dict(
        {
            "gov.irs.deductions.deductions_if_not_itemizing": {
                "2026-01-01.2100-12-31": ["standard_deduction"]
            }
        },
        country_id="us",
    )
    for reform in (neutralized, NeutralizeCharityReform):
        sim_neutral = Simulation(
            reform=reform,
            situation={
                "people": {
                    "adult": {
                        "age": {"2026": 40},
                        "employment_income": {"2026": 75_000},
                        "charitable_cash_donations": {"2026": 1_000},
                    }
                },
                "tax_units": {
                    "tu": {
                        "members": ["adult"],
                        "filing_status": {"2026": "SINGLE"},
                    }
                },
                "households": {
                    "hh": {"members": ["adult"], "state_code": {"2026": "ID"}}
                },
            },
        )
        assert sim_neutral.calculate("id_deductions", 2026)[0] == pytest.approx(
            16_100.0
        )


def test_direct_overrides_and_resolved_inputs_in_active_year():
    sim_override = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 40},
                    "employment_income": {"2026": 75_000},
                }
            },
            "tax_units": {
                "tu": {
                    "members": ["a"],
                    "filing_status": {"2026": "SINGLE"},
                    "charitable_deduction_for_non_itemizers": {"2026": 450},
                }
            },
            "households": {"hh": {"members": ["a"], "state_code": {"2026": "ID"}}},
        }
    )
    assert sim_override.calculate("id_deductions", 2026)[0] == pytest.approx(16_550.0)

    sim_resolved = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 40},
                    "employment_income": {"2026": 75_000},
                    "resolved_charitable_cash_donations_50_pct": {"2026": 500},
                }
            },
            "tax_units": {
                "tu": {"members": ["a"], "filing_status": {"2026": "SINGLE"}}
            },
            "households": {"hh": {"members": ["a"], "state_code": {"2026": "ID"}}},
        }
    )
    assert sim_resolved.calculate("id_deductions", 2026)[0] == pytest.approx(16_600.0)

    sim_explicit = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 40},
                    "employment_income": {"2026": 75_000},
                    "charitable_cash_donations_50_pct_orgs": {"2026": 300},
                }
            },
            "tax_units": {
                "tu": {"members": ["a"], "filing_status": {"2026": "SINGLE"}}
            },
            "households": {"hh": {"members": ["a"], "state_code": {"2026": "ID"}}},
        }
    )
    assert sim_explicit.calculate("id_deductions", 2026)[0] == pytest.approx(16_400.0)


def test_election_flip_retains_health_premium_subtraction():
    sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2026": 40},
                    "employment_income": {"2026": 75_000},
                    "health_insurance_premiums": {"2026": 6_000},
                    "charitable_cash_donations": {"2026": 1_000},
                }
            },
            "tax_units": {
                "tu": {
                    "members": ["a"],
                    "filing_status": {"2026": "SINGLE"},
                    "medical_expense_deduction": {"2026": 2_000},
                    "itemized_taxable_income_deductions": {"2026": 18_500},
                    "id_salt_deduction": {"2026": 0},
                }
            },
            "households": {"hh": {"members": ["a"], "state_code": {"2026": "ID"}}},
        }
    )
    assert bool(sim.calculate("id_itemizes", 2026)[0]) is False
    assert sim.calculate("id_deductions", 2026)[0] == pytest.approx(17_100.0)
    assert sim.calculate("id_health_insurance_premiums_subtraction", 2026)[
        0
    ] == pytest.approx(6_000.0)
