"""Invariant and regression tests for Batch 9 (MI, WI, RI) institutional Medicaid LTSS financial screens."""

import gc

import numpy as np
import pytest

from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system

_RELEASE_MEM_COUNTER = 0


@pytest.fixture(autouse=True)
def _release_simulation_memory():
    global _RELEASE_MEM_COUNTER
    yield
    _RELEASE_MEM_COUNTER += 1
    if _RELEASE_MEM_COUNTER % 16 == 0:
        gc.collect()
    else:
        gc.collect(1)


PERIOD = "2026-07"
YEAR = "2026"
FINANCIAL = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.financial
HOME_EQUITY = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
SSI = system.parameters.gov.ssa.ssi


def test_batch9_round2_regressions():
    """Verify Batch 9 Round-2 P1 #7 (WI post-build countable_income set_input) and P1 #9 (null care cost non-carryover)."""
    import numpy as np

    # 1 (P1 #7): Post-build set_input of $4,000 countable_income in WI with $100 care must FAIL (not become $0).
    sim_wi = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WI"}}},
        }
    )
    sim_wi.set_input("medicaid_ltss_countable_income", PERIOD, np.array([9_000.0]))
    assert not bool(sim_wi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #9): Explicit null for July cost_of_care in MI must NOT reactivate June's $3,639 care cost.
    sim_mi_null = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", "2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "mi_medicaid_ltss_shelter_area": {
                        "2026-06": "AREA_I",
                        "2026-07": "AREA_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000,
                        "2026-07": 4_000,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-06": 3_639, "2026-07": None},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_mi_null.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])
    assert not bool(
        sim_mi_null.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )


def test_batch9_round3_regressions():
    """Verify Batch 9 Round-3 WI explicit countable_income overrides gross and delete_arrays clears override."""
    import numpy as np

    # 1 (P1 #8): Start with $3,500 pension and $3,500 care, then set July
    # medicaid_ltss_countable_income = $4,000 -> must FAIL against $3,555 need.
    sim_wi_ov = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 3_500,
                        "2026-08": 0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_500},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert bool(sim_wi_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_wi_ov.set_input("medicaid_ltss_countable_income", PERIOD, np.array([9_000.0]))
    assert (
        float(sim_wi_ov.calculate("medicaid_ltss_countable_income", PERIOD)[0])
        == 9_000.0
    )
    assert not bool(sim_wi_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #9): Deleting a post-build countable_income input clears the
    # override and restores derived $0 income and eligibility.
    sim_wi_del = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WI"}}},
        }
    )
    sim_wi_del.set_input("medicaid_ltss_countable_income", PERIOD, np.array([9_000.0]))
    assert not bool(sim_wi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_wi_del.delete_arrays("medicaid_ltss_countable_income", PERIOD)
    assert (
        float(sim_wi_del.calculate("medicaid_ltss_countable_income", PERIOD)[0]) == 0.0
    )
    assert bool(sim_wi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch9_round4_regressions():
    """Guard Batch 9 Round-4 post-build hook regressions (care-cost set_input invalidation & delete_arrays preserving downstream inputs)."""
    # P1 #8: Post-build care-cost set_input invalidates cached MI eligibility.
    sim_coc = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "mi_medicaid_ltss_shelter_area": {"2026-07": "AREA_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 4_000},
                    "medicaid_ltss_cost_of_care": {"2026-07": 3_639},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_coc.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    sim_coc.set_input("medicaid_ltss_cost_of_care", "2026-07", np.array([0.0]))
    assert float(sim_coc.calculate("medicaid_ltss_cost_of_care", "2026-07")[0]) == 0.0
    assert not bool(sim_coc.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # P1 #9: Deleting a precision input preserves unrelated explicit inputs on downstream vars.
    sim_pres = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 2_000},
                    "medicaid_ltss_medically_needy_expenses": {"2026-07": 100},
                    "is_medicaid_ltss_income_eligible": {"2026-07": False},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert not bool(
        sim_pres.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )
    sim_pres.delete_arrays("medicaid_ltss_medically_needy_expenses", "2026-07")
    assert not bool(
        sim_pres.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0]
    )


def test_batch9_round5_regressions():
    """Verify Batch 9 Round-5 post-build reported-income invalidation and mixed-sim RI monthly_age isolation."""
    # 1 (P1 #1): Updating medicaid_ltss_reported_gross_unearned_income invalidates
    # cached QIT-adjusted income and eligibility in MI Area I.
    sim_mi_mut = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "mi_medicaid_ltss_shelter_area": {PERIOD: "AREA_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_639.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_mi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_mi_mut.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [8_000.0]
    )
    assert float(
        sim_mi_mut.calculate("medicaid_ltss_qit_adjusted_unearned_income", PERIOD)[0]
    ) == pytest.approx(8_000.0)
    assert not bool(sim_mi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #9): Mixed RI simulation where one person supplies monthly_age does NOT
    # cause an unrelated 75-year-old with annual age supplied to fail the minor gate.
    sim_ri_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "monthly_age": {PERIOD: 25},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ri_medicaid_ltss_has_medicare_eligibility_or_enrollment": {
                        PERIOD: True
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        }
    )
    assert list(
        sim_ri_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]


def test_batch9_round6_regressions():
    """Verify all 11 Batch 9 Round-6 P1 fixes across MI, WI, and RI."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Mutating WI individual resources invalidates aggregate resources & pathway/eligibility.
    sim_wi_mut = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_900.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert bool(
        sim_wi_mut.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    sim_wi_mut.set_input(
        "medicaid_ltss_individual_countable_resources", PERIOD, [2_100.0]
    )
    assert (
        float(sim_wi_mut.calculate("medicaid_ltss_countable_resources", PERIOD)[0])
        == 2_100.0
    )
    assert not bool(
        sim_wi_mut.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )

    # P1 #1b: Deleting MI FIP/RCA exclusion invalidates cached income eligibility.
    sim_mi_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                    "mi_medicaid_ltss_excluded_fip_and_rca": {PERIOD: 100.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_017.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert bool(sim_mi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_mi_del.get_holder("mi_medicaid_ltss_excluded_fip_and_rca").delete_arrays(PERIOD)
    assert not bool(sim_mi_del.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: Explicit False on a student-attendance simulation axis overrides annual full-time student fallback.
    sim_stu_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 20.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "MI"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_ssi_regularly_attending_student",
                        "period": PERIOD,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_stu_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]

    # P1 #4: Omitted-age WI adult fails asset test even when an unrelated person provides monthly_age=25.
    sim_age_iso = Simulation(
        situation={
            "people": {
                "wi_omitted": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 2_001.0},
                },
                "other_row": {
                    "monthly_age": {PERIOD: 25},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["wi_omitted"]},
                "m2": {"members": ["other_row"]},
            },
            "households": {
                "h1": {"members": ["wi_omitted"], "state_code": {YEAR: "WI"}},
                "h2": {"members": ["other_row"], "state_code": {YEAR: "WI"}},
            },
        }
    )
    assert not bool(
        sim_age_iso.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )


def test_batch9_round7_regressions():
    """Verify Batch 9 Round-7 integration fixes (SSI mutation/deletion, axis person isolation, cross-year DOB carry-forward)."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Mutating and deleting annual `ssi_unearned_income` refreshes cached WI gross income & eligibility.
    sim_ssi_mut = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 24_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert float(
        sim_ssi_mut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(2_000.0)
    assert bool(sim_ssi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_ssi_mut.set_input("ssi_unearned_income", YEAR, [48_000.0])
    assert float(
        sim_ssi_mut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(
        sim_ssi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_ssi_mut.get_holder("ssi_unearned_income").delete_arrays(YEAR)
    assert float(
        sim_ssi_mut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(sim_ssi_mut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: Simulation axes mark ONLY the targeted person, never unrelated people.
    sim_ax_stu = Simulation(
        situation={
            "people": {
                "first_ft_student": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 20.0},
                },
                "swept_student": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 20.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["first_ft_student"]},
                "m2": {"members": ["swept_student"]},
            },
            "households": {
                "h1": {"members": ["first_ft_student"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["swept_student"], "state_code": {YEAR: "MI"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_is_ssi_regularly_attending_student",
                        "period": PERIOD,
                        "index": 1,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    # first_ft_student stays True across both axis cells; swept_student flips [False, True].
    res_ax_stu = list(
        sim_ax_stu.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )
    assert res_ax_stu == [True, False, True, True]

    # P1 #3: Cross-year 2025 DOB carry-forward for Person A is preserved even when Person B has a 2026 DOB.
    sim_dob_cf = Simulation(
        situation={
            "people": {
                "ri_2025_dob": {
                    "birth_year": {"2025": 1961},
                    "social_security_birth_month": {"2025": 6},
                    "social_security_birth_day": {"2025": 15},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "other_2026_dob": {
                    "birth_year": {YEAR: 1990},
                    "social_security_birth_month": {YEAR: 3},
                    "social_security_birth_day": {YEAR: 10},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ri_medicaid_ltss_has_medicare_eligibility_or_enrollment": {
                        PERIOD: True
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ri_2025_dob"]},
                "m2": {"members": ["other_2026_dob"]},
            },
            "households": {
                "h1": {"members": ["ri_2025_dob"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["other_2026_dob"], "state_code": {YEAR: "RI"}},
            },
        }
    )
    assert list(
        sim_dob_cf.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    assert list(
        sim_dob_cf.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", PERIOD
        ).astype(bool)
    ) == [True, True]


def test_batch9_round8_regressions():
    """Verify Batch 9 Round-8 integration/hook/reform fixes (unemployment_compensation invalidation, multi-person ABD isolation, and mid-quarter cap reform consistency)."""
    from policyengine_core.reforms import Reform

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Mutating and deleting upstream annual `unemployment_compensation` invalidates cached LTSS results on root and branch.
    sim_uc = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "unemployment_compensation": {YEAR: 24_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(2_000.0)
    assert bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    # Branch mutation must NOT corrupt parent cache.
    br = sim_uc.get_branch("uc_branch")
    br.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert float(
        br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(br.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    # Root mutation and deletion must invalidate root cache.
    sim_uc.set_input("unemployment_compensation", YEAR, [48_000.0])
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_uc.get_holder("unemployment_compensation").delete_arrays(YEAR)
    assert float(
        sim_uc.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(sim_uc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: Another person supplying an annual `is_ssi_aged_blind_disabled` override does NOT turn an unrelated RI disabled row into UNMODELED.
    sim_abd_iso = Simulation(
        situation={
            "people": {
                "override_person": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "ri_disabled_row": {
                    "age": {YEAR: 45},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "ri_medicaid_ltss_has_medicare_eligibility_or_enrollment": {
                        PERIOD: True
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["override_person"]},
                "m2": {"members": ["ri_disabled_row"]},
            },
            "households": {
                "h1": {"members": ["override_person"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["ri_disabled_row"], "state_code": {YEAR: "RI"}},
            },
        }
    )
    assert list(
        sim_abd_iso.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # P2 #3: Mid-quarter quarterly-cap reform (July $30 -> August $80) stays consistent between pathway and income eligibility at the $2,982 floor.
    reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.exclusions.infrequent_or_irregular.unearned_quarterly_cap": {
                "2026-07-01.2026-07-31": 30,
                "2026-08-01.2026-12-31": 80,
            }
        },
        country_id="us",
    )
    sim_cap = Simulation(
        reform=reform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    # July had $50 irregular unearned (capped at July's $30 cap -> $30 used);
                    # August has $50 irregular unearned (remaining $80 - $30 = $50 excluded -> $3,050 - $50 - $20 = $2,980 <= $2,982 -> UNMODELED).
                    # If pathway mistakenly used August's $80 cap for July ($50 used -> only $30 left in Aug),
                    # pathway would see $3,000 > $2,982 (INSTITUTIONAL_MEDICALLY_NEEDY) while income_eligible saw $2,980 <= $2,982 (False)!
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-07": 50.0,
                        "2026-08": 50.0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_050.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_cap.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(sim_cap.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])


def test_batch9_round9_regressions():
    """Verify Batch 9 Round-9 Core-integration fixes (cold-start upstream cache invalidation before first LTSS query, WI start-month reformed CSRA, mixed-row Medicare isolation for RI 24-month SSDI, June-only receives_ssi non-carryover across pathway/income/resource/student, and temporary quarterly irregular-cap decrease preserving prior usage)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: First LTSS calculation after caching upstream ssi_unearned_income + mutating unemployment_compensation must recompute cleanly.
    sim_cold = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "unemployment_compensation": {YEAR: 24_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert float(sim_cold.calculate("ssi_unearned_income", YEAR)[0]) == 24_000.0
    sim_cold.set_input("unemployment_compensation", YEAR, np.array([48_000.0]))
    assert float(
        sim_cold.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(sim_cold.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #8: WI elected start-month resource test honors reformed $120,000 CSRA rather than $100,000 snapshot.
    class _WiCsra120kReform(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 120_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_csra)

    sim_wi_csra = Simulation(
        reform=_WiCsra120kReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        PERIOD: "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-06": "NONE", PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        PERIOD: 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-06": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-06": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-06": 200_000.0,
                        PERIOD: 200_000.0,
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-06": 2_000.0,
                        PERIOD: 2_000.0,
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-06": 110_000.0,
                        PERIOD: 110_000.0,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_020.0,
                        "2026-07": 4_020.0,
                        "2026-08": 4_020.0,
                        "2026-09": 4_020.0,
                        "2026-10": 4_020.0,
                        "2026-11": 4_020.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-06": 16_020.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        },
    )
    assert bool(
        sim_wi_csra.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0]
    )
    assert bool(sim_wi_csra.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # (Static mixed-Medicare & June-only SSI checks moved to baseline YAML Case 91.)

    # P2 #3: Temporary August quarterly irregular cap drop ($60/$20/$60) must NOT erase $60 already used in July.
    class _TempCapDropReform(Reform):
        def apply(self):
            p_node = self.parameters.gov.ssa.ssi.income.exclusions.infrequent_or_irregular.unearned_quarterly_cap
            p_node.update(period="2026-08", value=20)
            p_node.update(start="2026-09-01", value=60)

    sim_drop = Simulation(
        reform=_TempCapDropReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_100.0,
                        "2026-08": 3_000.0,
                        "2026-09": 3_040.0,
                    },
                    "medicaid_ltss_infrequent_or_irregular_unearned_income": {
                        "2026-07": 60.0,
                        "2026-09": 40.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-09": 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    # $60 used in July -> $0 remaining in September -> $3,040 - $20 = $3,020 > $2,982 -> INSTITUTIONAL_MEDICALLY_NEEDY (not UNMODELED).
    assert (
        sim_drop.calculate(
            "medicaid_ltss_financial_pathway", "2026-09"
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )


def test_batch9_round10_regressions():
    """Verify Batch 9 Round-10 Core/branch/reform regressions (P1 #1 parent write preserves
    child branch cache snapshot, P1 #10 future CSRA end date does not suppress Dec 2025 WI
    $50,000 floor, P1 #11 RI honors neutralized Medicare reforms, and P2 #1 parameter-backed
    earned income source list does not crash MI SGA)."""
    from policyengine_core.reforms import Reform

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Parent input write must NOT clear an existing child branch's cached arrays.
    sim_par = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_pension_income": {YEAR: 24_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert float(sim_par.calculate("ssi_unearned_income", YEAR)[0]) == pytest.approx(
        24_000.0
    )
    assert bool(sim_par.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    br = sim_par.get_branch("b9_r10_snap")
    assert br.get_holder("ssi_unearned_income").get_array(YEAR) is not None
    # Mutating parent must NOT clear child branch's cached array!
    sim_par.set_input("taxable_pension_income", YEAR, [48_000.0])
    br_arr = br.get_holder("ssi_unearned_income").get_array(YEAR)
    assert br_arr is not None
    assert float(br_arr[0]) == pytest.approx(24_000.0)

    # P1 #10: Future end="2026-12-31" on medicaid_ltss_csra must NOT suppress WI Dec 2025 $50,000 floor.
    class _FutureCsraEndReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_csra(Variable):
                end = "2026-12-31"

            self.update_variable(medicaid_ltss_csra)

    sim_wi_end = Simulation(
        reform=_FutureCsraEndReform,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_countable_resources": {
                        "2025-12": 2_000.0,
                        "2026-01": 2_000.0,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2025-12": 50_000.0,
                        "2026-01": 50_000.0,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 52_000.0,
                        "2026-01": 52_000.0,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2025-12": 3_500.0,
                        "2026-01": 3_500.0,
                        "2026-02": 3_500.0,
                        "2026-03": 3_500.0,
                        "2026-04": 3_500.0,
                        "2026-05": 3_500.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-01": 20_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "WI", YEAR: "WI"}}
            },
        },
    )
    assert bool(sim_wi_end.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])

    # P1 #11: Neutralizing is_medicare_eligible and medicare_enrolled blocks under-65 RI SPECIAL_INCOME.
    class _NeutralizeMedicareReform(Reform):
        def apply(self):
            self.neutralize_variable("is_medicare_eligible")
            self.neutralize_variable("medicare_enrolled")

    sim_mc_neut = Simulation(
        reform=_NeutralizeMedicareReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 64},
                    "social_security_disability": {YEAR: 12_000.0},
                    "months_receiving_social_security_disability": {YEAR: 24},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_mc_neut.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )

    # P2 #1: Parameter path in gov.ssa.ssi.income.sources.earned does not crash MI SGA
    # or is_medicaid_ltss_income_eligible even without a reported wages override.
    earned_param_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.earned": {
                "2026-01-01.2100-12-31": [
                    "employment_income",
                    "self_employment_income",
                    "gov.ssa.ssi.amount.individual",
                ]
            }
        },
        country_id="us",
    )
    sim_mi_ep = Simulation(
        reform=earned_param_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "employment_income": {YEAR: 12_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert (
        sim_mi_ep.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_mi_ep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P1 #7: 3-point sweep of wi_medicaid_ltss_notified_deductible_amount from
    # $132,000.00 to $132,000.02 captures exact float64 residual at midpoint $132,000.01.
    sim_wi_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 30_000.0,
                        "2026-08": 30_000.0,
                        "2026-09": 30_000.0,
                        "2026-10": 30_000.0,
                        "2026-11": 30_000.0,
                        "2026-12": 30_000.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
            "axes": [
                [
                    {
                        "name": "wi_medicaid_ltss_notified_deductible_amount",
                        "min": 132_000.00,
                        "max": 132_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    wi_ax_el = sim_wi_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert list(wi_ax_el) == [True, True, False]

    # R11 P1 #10: Lowering Medicare min_age to 60 makes an otherwise qualifying 62yo
    # RI applicant Medicare-eligible and routes them to SPECIAL_INCOME / True.
    mc_age60_reform = Reform.from_dict(
        {"gov.hhs.medicare.eligibility.min_age": {"2026-01-01.2100-12-31": 60}},
        country_id="us",
    )
    sim_ri_mc60 = Simulation(
        reform=mc_age60_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 62},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert bool(sim_ri_mc60.calculate("is_medicare_eligible", YEAR)[0])
    assert (
        sim_ri_mc60.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_ri_mc60.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R11 P2 #2: Same-value write inside a child branch preserves unrelated cached arrays
    # even when the simulation has never calculated LTSS.
    from policyengine_core import periods as pe_periods

    sim_noop = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 40},
                    "employment_income": {YEAR: 50_000.0},
                    "taxable_pension_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    br_noop = sim_noop.get_branch("child_noop")
    br_noop.set_input("employment_income", YEAR, [50_000.0])
    _ = br_noop.calculate("is_adult", YEAR)
    adult_h = br_noop.get_holder("is_adult")
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )
    br_noop.set_input("employment_income", YEAR, [50_000.0])
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )
    # R12 P2 #1 & R13 P2 #3: Direct Holder.set_input("2026", ...) array & scalar no-ops preserve unrelated cache.
    emp_h = br_noop.get_holder("employment_income")
    emp_h.set_input(
        YEAR, np.array([50_000.0], dtype=np.float32), branch_name=br_noop.branch_name
    )
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )
    emp_h.set_input(YEAR, 50_000.0, branch_name=br_noop.branch_name)
    assert pe_periods.period(YEAR) in adult_h.get_known_periods(
        branch_name=br_noop.branch_name
    )

    # R12 P1 #2: Direct gross earned override ($2,090.25) isolated from reported gross earned ($2,090.13) residual.

    sim_r12_ge_ov = Simulation(
        situation={
            "people": {
                "direct_override": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_090.13},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 2_090.25},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 400.25},
                }
            },
            "marital_units": {"m2": {"members": ["direct_override"]}},
            "households": {
                "h2": {"members": ["direct_override"], "state_code": {YEAR: "MI"}}
            },
        }
    )
    assert (
        sim_r12_ge_ov.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_r12_ge_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R12 P1 #3: Sweeping one RI claimant's direct gross unearned income preserves second claimant's annual pension.
    sim_r12_ax_gu = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 48_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_gross_unearned_income",
                        "index": 0,
                        "min": 3_200.0,
                        "max": 3_201.0,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    pw_gu = sim_r12_ax_gu.calculate(
        "medicaid_ltss_financial_pathway", PERIOD
    ).decode_to_str()
    el_gu = sim_r12_ax_gu.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert list(pw_gu[1::2]) == [
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]
    assert list(el_gu[1::2]) == [False, False]

    # R12 P1 #4: Direct gross unearned input in situation keeps override precedence under a formula reform.
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    class _Gu4200Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 4_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r12_gu_ref = Simulation(
        reform=_Gu4200Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "mi_medicaid_ltss_shelter_area": {PERIOD: "AREA_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert bool(sim_r12_gu_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R12 P1 #5: WI revised Oct notice ($21,020 after July $22,020) does not double-subtract Oct's -$1,000 drop.
    sim_r12_rev = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-10": "INSTITUTIONAL",
                        "2026-11": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-10": "NONE",
                        "2026-11": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-10": 1,
                        "2026-11": 1,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {
                        "2026-07": 0,
                        "2026-10": 3,
                        "2026-11": 4,
                    },
                    "wi_medicaid_ltss_notified_deductible_amount": {
                        "2026-07": 22_020.0,
                        "2026-10": 21_020.0,
                    },
                    "wi_medicaid_ltss_notified_monthly_countable_income": {
                        "2026-07": 5_000.0,
                        "2026-08": 5_000.0,
                        "2026-09": 5_000.0,
                        "2026-10": 5_000.0,
                        "2026-11": 5_000.0,
                        "2026-12": 5_000.0,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_020.0,
                        "2026-08": 5_020.0,
                        "2026-09": 5_020.0,
                        "2026-10": 4_020.0,
                        "2026-11": 4_020.0,
                        "2026-12": 4_020.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-11": 18_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
        }
    )
    assert not bool(
        sim_r12_rev.calculate("is_medicaid_ltss_income_eligible", "2026-11")[0]
    )
    sim_r12_rev.set_input(
        "medicaid_ltss_medically_needy_expenses", "2026-11", [19_020.0]
    )
    assert bool(sim_r12_rev.calculate("is_medicaid_ltss_income_eligible", "2026-11")[0])

    # R12 P1 #6 & #7: Crossed 3x2 WI deductible x age axes use xy order & tile existing direct residuals.
    sim_r12_xy = Simulation(
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 30_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WI"}}},
            "axes": [
                [
                    {
                        "name": "wi_medicaid_ltss_notified_deductible_amount",
                        "min": 132_000.00,
                        "max": 132_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ],
                [
                    {
                        "name": "age",
                        "min": 70,
                        "max": 80,
                        "count": 2,
                        "period": YEAR,
                    }
                ],
            ],
        }
    )
    assert list(
        sim_r12_xy.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True, False, True, True, False]

    sim_r12_tile = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 30_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "wi_medicaid_ltss_notified_deductible_amount": {PERIOD: 132_000.01},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 30_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_medically_needy_expenses": {PERIOD: 132_000.01},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WI"}},
            },
            "axes": [
                [
                    {
                        "name": "wi_medicaid_ltss_notified_deductible_amount",
                        "index": 0,
                        "min": 132_000.00,
                        "max": 132_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    el_tile = sim_r12_tile.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
        bool
    )
    assert list(el_tile[0::2]) == [True, True, False]
    assert list(el_tile[1::2]) == [True, True, True]

    # R12 P1 #11: Unrelated Idaho row does not trigger AttributeError on parameter-backed SSI earned sources.
    sim_r12_id = Simulation(
        reform=earned_param_reform,
        situation={
            "people": {
                "mi_p": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 1_000.0},
                },
                "id_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["mi_p"]}, "m2": {"members": ["id_p"]}},
            "households": {
                "h1": {"members": ["mi_p"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["id_p"], "state_code": {YEAR: "ID"}},
            },
        },
    )
    assert bool(sim_r12_id.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R13 P1 #5: Midyear July 2026 Medicare min_age=60 reform grants SPECIAL_INCOME in RI for July monthly_age=60.
    mc_age60_midyear_reform = Reform.from_dict(
        {"gov.hhs.medicare.eligibility.min_age": {"2026-07-01.2100-12-31": 60}},
        country_id="us",
    )
    sim_r13_mid = Simulation(
        reform=mc_age60_midyear_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 59},
                    "monthly_age": {PERIOD: 60},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "immigration_status": {YEAR: "CITIZEN"},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_r13_mid.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_r13_mid.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R13 P1 #11: Countable-income reform returning $6,000 still honors direct override $3,200 in MI spenddown.
    class _Ci6000Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_r13_ci_ov = Simulation(
        reform=_Ci6000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "mi_medicaid_ltss_shelter_area": {PERIOD: "AREA_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert float(
        sim_r13_ci_ov.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(3_200.0)
    assert bool(sim_r13_ci_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R13 P1 #12: Countable-income axis on A preserves B's $4,000 pension and routes A to SPECIAL_INCOME pass.
    sim_r13_ci_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 48_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "index": 0,
                        "min": 2_500.0,
                        "max": 2_501.0,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    ci_ax_v = sim_r13_ci_ax.calculate("medicaid_ltss_countable_income", PERIOD)
    pw_ci_ax = sim_r13_ci_ax.calculate(
        "medicaid_ltss_financial_pathway", PERIOD
    ).decode_to_str()
    el_ci_ax = sim_r13_ci_ax.calculate(
        "is_medicaid_ltss_income_eligible", PERIOD
    ).astype(bool)
    assert list(ci_ax_v) == pytest.approx([2_500.0, 4_000.0, 2_501.0, 4_000.0])
    assert list(pw_ci_ax) == [
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]
    assert list(el_ci_ax) == [True, False, True, False]

    # R13 P1 #13: Future-only 2027 gross-unearned reform must NOT erase B's 2026 annual pension when A gives direct 2026 gross.
    class _Future2027GuReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, 4_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_r13_fut = Simulation(
        reform=_Future2027GuReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 3_200.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 48_000.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert float(
        sim_r13_fut.calculate("medicaid_ltss_gross_unearned_income", PERIOD)[1]
    ) == pytest.approx(4_000.0)
    assert not bool(
        sim_r13_fut.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )

    # R13 P1 #14: SGA gate honors reformed medicaid_ltss_gross_earned_income returning $2,500 -> UNMODELED / False.
    class _Ge2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r13_sga = Simulation(
        reform=_Ge2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert (
        sim_r13_sga.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        sim_r13_sga.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R14 P1 #1: WI revised October notice with $0.90 drop ($22,019.10) does NOT
    # accept stale $5,000 schedule under 0.5-cent tolerance, and non-flat revised
    # October notice ($20,920 for $4,900 Oct + $4,500 Nov-Dec) does NOT subtract
    # another $800 via flat fallback.
    sim_wi_rev = Simulation(
        situation={
            "people": {
                "tiny_drop": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        f"2026-{m:02d}": "INSTITUTIONAL" for m in range(7, 13)
                    },
                    "medicaid_ltss_waiver": {
                        f"2026-{m:02d}": "NONE" for m in range(7, 13)
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        f"2026-{m:02d}": 1 for m in range(7, 13)
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {
                        "2026-07": 0,
                        "2026-10": 3,
                        "2026-11": 4,
                    },
                    "wi_medicaid_ltss_notified_deductible_amount": {
                        "2026-07": 22_020.0,
                        "2026-10": 22_019.10,
                    },
                    "wi_medicaid_ltss_notified_monthly_countable_income": {
                        f"2026-{m:02d}": 5_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_020.0,
                        "2026-08": 5_020.0,
                        "2026-09": 5_020.0,
                        "2026-10": 5_019.70,
                        "2026-11": 5_019.70,
                        "2026-12": 5_019.70,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-11": 22_019.0},
                },
                "nonflat_rev": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        f"2026-{m:02d}": "INSTITUTIONAL" for m in range(7, 13)
                    },
                    "medicaid_ltss_waiver": {
                        f"2026-{m:02d}": "NONE" for m in range(7, 13)
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        f"2026-{m:02d}": 1 for m in range(7, 13)
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {
                        "2026-07": 0,
                        "2026-10": 3,
                        "2026-11": 4,
                    },
                    "wi_medicaid_ltss_notified_deductible_amount": {
                        "2026-07": 22_020.0,
                        "2026-10": 20_920.0,
                    },
                    "wi_medicaid_ltss_notified_monthly_countable_income": {
                        f"2026-{m:02d}": 5_000.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_020.0,
                        "2026-08": 5_020.0,
                        "2026-09": 5_020.0,
                        "2026-10": 4_920.0,
                        "2026-11": 4_520.0,
                        "2026-12": 4_520.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-11": 20_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["tiny_drop"]},
                "m2": {"members": ["nonflat_rev"]},
            },
            "households": {
                "h1": {"members": ["tiny_drop"], "state_code": {YEAR: "WI"}},
                "h2": {"members": ["nonflat_rev"], "state_code": {YEAR: "WI"}},
            },
        }
    )
    assert list(
        sim_wi_rev.calculate("is_medicaid_ltss_income_eligible", "2026-11").astype(bool)
    ) == [False, False]

    # R14 P1 #5: Midyear Medicare quarters threshold reform (40 -> 41 on July 1)
    # disables derived medicare_enrolled in July for a 40-quarter 2-year LPR.
    sim_ri_midmc = Simulation(
        reform=Reform.from_dict(
            {
                "gov.hhs.medicare.part_a.premium_free_quarters_threshold": {
                    "2026-07-01.2026-12-31": 41
                }
            },
            country_id="us",
        ),
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 65},
                    "social_security_birth_month": {YEAR: 7},
                    "social_security_birth_day": {YEAR: 15},
                    "is_blind": {YEAR: True},
                    "immigration_status": {YEAR: "LEGAL_PERMANENT_RESIDENT"},
                    "years_since_us_entry": {YEAR: 2},
                    "medicare_quarters_of_coverage": {YEAR: 40},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_ri_midmc.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        sim_ri_midmc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R14 P1 #8: Exact float64 derived IRWE ($133,162.13 wages - $131,472.13 IRWE = $1,690.00)
    # ties SGA exactly without float32 rounding to $1,690.005 -> SPECIAL_INCOME & PASS.
    sim_irwe_hi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 133_162.13},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_nonrecurring_payment": {PERIOD: 131_472.13},
                    "medicaid_ltss_cost_of_care": {PERIOD: 100_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    assert (
        sim_irwe_hi.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_irwe_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R14 P1 #10: Pre-2026 explicit medicaid_ltss_csra ($50,000 in Dec 2025) is
    # preserved directly instead of redirected to override where no pre-2026 formula runs.
    sim_pre26_csra = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {
                        "2025-12": "INSTITUTIONAL",
                        "2026-01": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2025-12": "NONE", "2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2025-12": 1,
                        "2026-01": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2025-12": True,
                        "2026-01": True,
                    },
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2025-12": True,
                        "2026-01": False,
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2025-12": 60_000.0
                    },
                    "medicaid_ltss_csra": {"2025-12": 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2025-12": 2_000.0,
                        "2026-01": 2_000.0,
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        "2025-12": 50_000.0,
                        "2026-01": 50_000.0,
                    },
                    "wi_medicaid_ltss_deductible_budget_start_offset": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2025-12": 4_000.0,
                        "2026-01": 4_000.0,
                    },
                    "medicaid_ltss_medically_needy_expenses": {"2026-01": 30_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {"members": ["a"], "state_code": {"2025": "WI", YEAR: "WI"}}
            },
        }
    )
    assert float(
        sim_pre26_csra.calculate("medicaid_ltss_csra", "2025-12")[0]
    ) == pytest.approx(50_000.0)
    assert bool(
        sim_pre26_csra.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0]
    )

    # R14 P1 #11: Direct medicaid_ltss_countable_income=$4,000 with $5,000 gross
    # earned under a $6,000 countable-income reform routes RI to MEDICALLY_NEEDY & PASSES.
    class _Ci6000Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_ri_ci_ref = Simulation(
        reform=_Ci6000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_000.0},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_705.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_ri_ci_ref.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_ri_ci_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R14 P1 #14: Mixed direct ($1,500) + unsupplied row under $2,500 gross earned
    # income reform evaluates reformed $2,500 for unsupplied row B -> [SPECIAL_INCOME, UNMODELED].
    sim_sga_mix = Simulation(
        reform=_Ge2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert list(
        sim_sga_mix.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED"]

    # R14 P2 #3: Same-value scalar write (400.0) on child branch preserves cached dependent.
    sim_sc_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 400.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        }
    )
    br_sc = sim_sc_br.get_branch("r14_scalar_noop")
    br_sc.calculate("medicaid_ltss_impairment_related_work_expenses", PERIOD)
    irwe_dep_h = br_sc.get_holder("medicaid_ltss_impairment_related_work_expenses")
    assert irwe_dep_h.get_array(PERIOD, branch_name="r14_scalar_noop") is not None
    br_sc.get_holder("medicaid_ltss_irwe_monthly_payments").set_input(
        PERIOD, 400.0, branch_name="r14_scalar_noop"
    )
    assert irwe_dep_h.get_array(PERIOD, branch_name="r14_scalar_noop") is not None

    # (Pure-policy WI 2-person exempt interest, shared couple gift cap, RI $90
    # reduced VA pension / restitution / floor, and RI 2025 DOB Medicare cases
    # live in YAML Case 94 per CLAUDE.md test-design guidance.)

    # R15 P1 #4 + R16 P1 #3: Mixed batch where Row A uses direct
    # medicaid_ltss_countable_income=$4,000 and Row B uses companion
    # medicaid_ltss_countable_income_override=$4,000 under a $6,000 reform —
    # BOTH pass medically needy at $2,705 care + $75 PNA ($1,200 MNIL).
    sim_ri_ci_low_e = Simulation(
        reform=_Ci6000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_705.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_income_override": {PERIOD: 4_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_705.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert list(
        sim_ri_ci_low_e.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    assert list(
        sim_ri_ci_low_e.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, True]

    # R16 P1 #4: Under Medicare min_age=60 reform, monthly_age=60 + birth_month=7
    # (without explicit annual age or birth_year) still passes (no age=40 fallback).
    sim_ri_mc60_bm = Simulation(
        reform=Reform.from_dict(
            {"gov.hhs.medicare.eligibility.min_age": {"2026-01-01.2100-12-31": 60}},
            country_id="us",
        ),
        situation={
            "people": {
                "a": {
                    "monthly_age": {PERIOD: 60},
                    "social_security_birth_month": {YEAR: 7},
                    "is_blind": {YEAR: True},
                    "immigration_status": {YEAR: "CITIZEN"},
                    "medicare_quarters_of_coverage": {YEAR: 40},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_ri_mc60_bm.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(sim_ri_mc60_bm.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R16 P1 #5 + R17 P1 #5 / P2 #2: Formula-free parameter-backed string `adds`
    # list (including Core bracket path) in mixed batch preserves $2,500 earnings
    # & $400.12 IRWE -> UNMODELED ($2,099.88 > $1,690 SGA).
    class _ParamAddsGeReformR16(Reform):
        def apply(self):
            from policyengine_core.parameters import (
                Parameter,
                ParameterNode,
                ParameterScale,
            )
            from policyengine_us.model_api import MONTH, USD, Person

            class medicaid_ltss_gross_earned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed gross earned income"
                unit = USD
                definition_period = MONTH
                adds = "gov.test_r17_earned_sources.main"
                subtracts = ["gov.test_r17_scale[0].amount"]

            def _add_param(parameters):
                if "test_r17_earned_sources" not in parameters.gov.children:
                    node = ParameterNode("test_r17_earned_sources", data={})
                    node.add_child(
                        "main",
                        Parameter(
                            "main",
                            {
                                "values": {
                                    "2026-01-01": [
                                        "medicaid_ltss_reported_gross_earned_income"
                                    ]
                                }
                            },
                        ),
                    )
                    parameters.gov.add_child("test_r17_earned_sources", node)
                if "test_r17_scale" not in parameters.gov.children:
                    scale = ParameterScale(
                        "test_r17_scale",
                        file_path=None,
                        data={
                            "brackets": [
                                {
                                    "threshold": {"2026-01-01": 0},
                                    "amount": {"2026-01-01": 409.88},
                                }
                            ]
                        },
                    )
                    parameters.gov.add_child("test_r17_scale", scale)
                return parameters

            self.modify_parameters(_add_param)
            self.replace_variable(medicaid_ltss_gross_earned_income)

    sim_r16_adds = Simulation(
        reform=_ParamAddsGeReformR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 400.12},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    # $2,500 - $409.88 (bracketed subtraction) - $400.12 (IRWE) = $1,690.00 exact <= $1,690 SGA -> SPECIAL_INCOME
    # (if bracketed subtraction were skipped, $2,500 - $400.12 = $2,099.88 > $1,690 SGA -> UNMODELED).
    assert (
        sim_r16_adds.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[1]
        == "SPECIAL_INCOME"
    )

    # R16 P1 #6: Mixed-batch reformed formula returning $2,090.12 with $400.12
    # IRWE preserves exact cents at the $1,690 SGA tie -> SPECIAL_INCOME.
    class _Ge2090_12ReformR16(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 2_090.12, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r16_cents = Simulation(
        reform=_Ge2090_12ReformR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 400.12},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert (
        sim_r16_cents.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[1]
        == "SPECIAL_INCOME"
    )

    # R16 P1 #7: Income budget uses effective gross earned helper in mixed batches
    # (75yo RI applicant with $6,000 reformed wages & no care fails even with direct peer).
    class _Ge6000ReformR16(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r16_ri_bud = Simulation(
        reform=_Ge6000ReformR16,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert not bool(
        sim_r16_ri_bud.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1]
    )

    # R15 P1 #5: Mixed reformed $2,500 earnings reach IRWE ($900 -> $1,600 <= $1,690 SGA
    # -> SPECIAL_INCOME), AND defined_for=is_blind masks nonblind row B to $0.
    sim_sga_irwe_mix = Simulation(
        reform=_Ge2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 900.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert float(
        sim_sga_irwe_mix.calculate(
            "medicaid_ltss_impairment_related_work_expenses", PERIOD
        )[1]
    ) == pytest.approx(900.0)
    assert list(
        sim_sga_irwe_mix.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    class _Ge2500BlindOnlyReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                defined_for = "is_blind"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_sga_def_for = Simulation(
        reform=_Ge2500BlindOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_earned_income": {PERIOD: 1_500.0},
                },
                "b": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "MI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "MI"}},
            },
        },
    )
    assert list(
        sim_sga_def_for.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]

    # R15 P2 #2 + R16 P2 #1: Same-value scalar write to medicaid_ltss_cost_of_care
    # on child branch (both period-keyed AND inline scalar via default_input_period)
    # preserves cached eligibility result.
    sim_coc_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 8_740.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 7_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        }
    )
    br_coc = sim_coc_br.get_branch("r15_coc_scalar_noop")
    assert bool(br_coc.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    coc_dep_h = br_coc.get_holder("is_medicaid_ltss_income_eligible")
    assert coc_dep_h.get_array(PERIOD, branch_name="r15_coc_scalar_noop") is not None
    br_coc.get_holder("medicaid_ltss_cost_of_care").set_input(
        PERIOD, 7_500.0, branch_name="r15_coc_scalar_noop"
    )
    assert coc_dep_h.get_array(PERIOD, branch_name="r15_coc_scalar_noop") is not None

    sim_coc_inline = Simulation(
        default_input_period=PERIOD,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": "INSTITUTIONAL",
                    "medicaid_ltss_waiver": "NONE",
                    "medicaid_ltss_non_delaware_assistance_unit_size": 1,
                    "medicaid_ltss_reported_gross_unearned_income": 8_740.0,
                    "medicaid_ltss_cost_of_care": 7_500.0,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    br_coc2 = sim_coc_inline.get_branch("r16_inline_coc_noop")
    assert bool(br_coc2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    coc_dep_h2 = br_coc2.get_holder("is_medicaid_ltss_income_eligible")
    assert coc_dep_h2.get_array(PERIOD, branch_name="r16_inline_coc_noop") is not None
    br_coc2.get_holder("medicaid_ltss_cost_of_care").set_input(
        PERIOD, 7_500.0, branch_name="r16_inline_coc_noop"
    )
    assert coc_dep_h2.get_array(PERIOD, branch_name="r16_inline_coc_noop") is not None

    # R17 P1 #3: RI unrelated companion override preserves no-gross $6,000 reformed
    # individual countable income -> INSTITUTIONAL_MEDICALLY_NEEDY; same-row direct
    # $4,000.01 + companion $4,000.02 preserves companion cents for exact $1,200 tie.
    class _IndCi6000ReformR17(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_r17_ri_ov = Simulation(
        reform=_IndCi6000ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 131_072.01},
                    "medicaid_ltss_countable_income_override": {PERIOD: 131_072.02},
                    "ri_medicaid_ltss_private_pay_rate": {PERIOD: 140_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 129_777.02},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "RI"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "RI"}},
            },
        },
    )
    assert list(
        sim_r17_ri_ov.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    # b: $131,072.02 - $20 - $75 PNA - $129,777.02 = $1,200.00 exact <= $1,200 -> True.
    assert bool(sim_r17_ri_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R17 P1 #5b: Single-row $131,072.01 reformed gross-earned formula less
    # $129,382.01 IRWE preserves exact float64 cents at the $1,690 SGA tie.
    class _Ge131072_01ReformR17(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 131_072.01, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r17_solo_ge = Simulation(
        reform=_Ge131072_01ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 50},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_irwe_working_when_paid": {PERIOD: True},
                    "medicaid_ltss_irwe_monthly_payments": {PERIOD: 129_382.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "MI"}}},
        },
    )
    assert (
        sim_r17_solo_ge.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )

    # R17 P1 #6b: RI reformed wages ($7,085) ignores lower-priority reported-wage
    # precision residual ($131,072.03) -> countable = ($7,085 - $85)/2 = $3,500;
    # $3,500 - $75 PNA - $2,225 care = $1,200.00 exact -> True.
    class _Ge7085ReformR17(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 7_085.0, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r17_ri_ref_e = Simulation(
        reform=_Ge7085ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 131_072.03},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_225.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert bool(
        sim_r17_ri_ref_e.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R17 P2 #1: Inline medicaid_ltss_cost_of_care: null with year-wide default_input_period
    # must NOT create explicit residual inputs.
    sim_r17_null_coc = Simulation(
        default_input_period=YEAR,
        situation={
            "people": {
                "a": {
                    "age": 75,
                    "medicaid_ltss_cost_of_care": None,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": "RI"}},
        },
    )
    assert not list(
        sim_r17_null_coc.get_holder(
            "medicaid_ltss_cost_of_care_precision_residual"
        ).get_input_periods()
    )

    # R18 P1 #4: Period-keyed direct override ($131,072.01) must NOT overwrite
    # an inline companion override ($131,072.02) for the same month, and a
    # subsequent direct set_input must also preserve the companion cents.
    sim_r18_ov_inline = Simulation(
        default_input_period=PERIOD,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 131_072.01},
                    "medicaid_ltss_countable_income_override": 131_072.02,
                    "ri_medicaid_ltss_private_pay_rate": {PERIOD: 200_000.0},
                    # $131,072.02 - $20 - $75 - $129,777.01 = $1,200.01 > $1,200 -> False
                    # (if overwritten by $131,072.01 -> $1,200.00 -> True!)
                    "medicaid_ltss_cost_of_care": {PERIOD: 129_777.01},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert not bool(
        sim_r18_ov_inline.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    sim_r18_ov_inline.set_input("medicaid_ltss_countable_income", PERIOD, [131_072.01])
    assert not bool(
        sim_r18_ov_inline.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R18 P1 #5: Reformed medicaid_ltss_individual_countable_income ($6,000, no gross)
    # reaches INSTITUTIONAL_MEDICALLY_NEEDY and passes RI spenddown with $5,000 care.
    class _IndCi6000ReformR18(Reform):
        def apply(self):
            class medicaid_ltss_individual_countable_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_individual_countable_income)

    sim_r18_ind_ref = Simulation(
        reform=_IndCi6000ReformR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_r18_ind_ref.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(
        sim_r18_ind_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # R18 P1 #6: RI reformed wages ($6,049 -> exact $2,982 countable) must NOT
    # pick up lower-priority reported-wage residual ($131,072.02) in pathway.
    class _Ge6049ReformR18(Reform):
        def apply(self):
            class medicaid_ltss_gross_earned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 6_049.0, dtype=np.float64)

            self.update_variable(medicaid_ltss_gross_earned_income)

    sim_r18_ri_pw = Simulation(
        reform=_Ge6049ReformR18,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 131_072.02},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert (
        sim_r18_ri_pw.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )

    # R18 P1 #7: With reformed gross wages ($7,085), an explicit $8,000
    # medicaid_ltss_qit_adjusted_earned_income input takes precedence in RI
    # eligibility: ($8,000 - $85)/2 = $3,957.50 -> $3,957.50 - $75 - $2,225 = $1,657.50 > $1,200 -> False.
    sim_r18_adj_ov = Simulation(
        reform=_Ge7085ReformR17,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_earned_income": {PERIOD: 8_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_225.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "RI"}}},
        },
    )
    assert not bool(
        sim_r18_adj_ov.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )


def test_batch9_round20_companion_precedence_and_dense_set_input():
    """Batch 9 Round-20 regressions: inline companion preserves other-month source,
    equivalent period keys clear source residual, and dense set_input updates
    non-explicit persons' synthesized overrides while preserving explicit ones.
    """
    from policyengine_us import Simulation

    # 1. Inline July companion preserves separate June $6,000 source input.
    sim_inline = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {
                        "2026-06": "INSTITUTIONAL",
                        "2026-07": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-06": "NONE",
                        "2026-07": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-06": 1,
                        "2026-07": 1,
                    },
                    "medicaid_ltss_countable_income": {"2026-06": 6_000.0},
                    "medicaid_ltss_countable_income_override": 2_000.0,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2026: "RI"}}},
        },
        default_input_period="2026-07",
    )
    assert (
        sim_inline.calculate(
            "medicaid_ltss_financial_pathway", "2026-06"
        ).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert float(
        sim_inline.calculate("medicaid_ltss_countable_income", "2026-06")[0]
    ) == pytest.approx(6_000.0, abs=0.01)
    assert (
        sim_inline.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 2. Equivalent July period keys ("month:2026-07" companion vs "2026-07" source)
    # discard the superseded source residual.
    sim_equiv = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_countable_income": {"2026-07": 131_072.02},
                    "medicaid_ltss_countable_income_override": {
                        "month:2026-07": 2_982.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2026: "RI"}}},
        }
    )
    assert float(
        sim_equiv.calculate(
            "medicaid_ltss_countable_income_override_precision_residual", "2026-07"
        )[0]
    ) == pytest.approx(0.0, abs=1e-9)
    assert (
        sim_equiv.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 3. Dense set_input updates non-explicit person's synthesized override
    # while keeping explicit companion person intact.
    sim_dense = Simulation(
        situation={
            "people": {
                "p_exp": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_countable_income_override": {"2026-07": 6_000.0},
                },
                "p_src": {
                    "age": {2026: 75},
                    "is_ssi_aged_blind_disabled": {2026: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_countable_income": {"2026-07": 6_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_exp"]},
                "m2": {"members": ["p_src"]},
            },
            "households": {
                "h1": {"members": ["p_exp"], "state_code": {2026: "RI"}},
                "h2": {"members": ["p_src"], "state_code": {2026: "RI"}},
            },
        }
    )
    assert list(
        sim_dense.calculate("medicaid_ltss_countable_income_override", "2026-07")
    ) == pytest.approx([6_000.0, 6_000.0], abs=0.01)
    sim_dense.set_input("medicaid_ltss_countable_income", "2026-07", [500.0, 2_000.0])
    assert list(
        sim_dense.calculate("medicaid_ltss_countable_income_override", "2026-07")
    ) == pytest.approx([6_000.0, 2_000.0], abs=0.01)
    assert list(
        sim_dense.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["INSTITUTIONAL_MEDICALLY_NEEDY", "SPECIAL_INCOME"]
