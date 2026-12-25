"""Invariant and regression tests for Batch 8 (WY, VA, PA) institutional Medicaid LTSS financial screens."""

import gc

import numpy as np
import pytest

from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.system import system


@pytest.fixture(autouse=True)
def _release_simulation_memory():
    yield
    gc.collect()


PERIOD = "2026-07"
YEAR = "2026"
FINANCIAL = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.financial
HOME_EQUITY = system.parameters.gov.hhs.medicaid.eligibility.long_term_care.home_equity
SSI = system.parameters.gov.ssa.ssi


def test_batch8_round3_non_yaml_regressions():
    """Guard Batch 8 Round-3 non-YAML regressions: post-build countable_income override, pre-2026 preservation, VA tax-assessed 2-point axis precision, and direct-vs-reported residual isolation."""
    # 1 (P1 #10a): Post-build set_input on medicaid_ltss_countable_income updates VA pathway & eligibility.
    sim_va = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_900},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_600},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        sim_va.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    sim_va.set_input("medicaid_ltss_countable_income", PERIOD, [3_000.0])
    assert (
        sim_va.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    assert bool(sim_va.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 2 (P1 #10b): Pre-2026 situation input on medicaid_ltss_countable_income stays intact (not zeroed).
    sim_pre26 = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_countable_income": {"2025-12": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {2025: "VA"}}},
        }
    )
    assert float(
        sim_pre26.calculate("medicaid_ltss_countable_income", "2025-12")[0]
    ) == pytest.approx(3_000.0, abs=0.01)

    # 3 (P2 #1a): VA 2-point tax-assessed axis preserves exact float64 cent precision [752000.00, 752000.01].
    sim_va_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "period": PERIOD,
                        "index": 0,
                        "min": 752_000.00,
                        "max": 752_000.01,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(sim_va_ax.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
    ]

    # 4 (P2 #1b): Reported gross residual must not pollute superseding direct gross input.
    sim_res_iso = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 140_441.96
                    },
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 4_000.00},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_558.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_res_iso.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round3_regressions():
    """Verify Batch 8 Round-3 fixes (P1 #3, P1 #4, P2 #1)."""
    import numpy as np

    # 1 (P1 #3): Unrelated household's August VA Aid & Attendance must NOT carry
    # another applicant's July-only VA Aid & Attendance into August.
    sim_wy = Simulation(
        situation={
            "people": {
                "wy_a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500,
                        "2026-08": 3_500,
                    },
                    "medicaid_ltss_va_aid_and_attendance_income": {"2026-07": 1_000},
                },
                "wy_b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-08": 3_500},
                    "medicaid_ltss_va_aid_and_attendance_income": {"2026-08": 1_000},
                },
            },
            "marital_units": {"m1": {"members": ["wy_a"]}, "m2": {"members": ["wy_b"]}},
            "households": {
                "h1": {"members": ["wy_a"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["wy_b"], "state_code": {YEAR: "WY"}},
            },
        }
    )
    assert bool(sim_wy.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    assert not bool(sim_wy.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])

    # 2 (P1 #4a): Updating PA August countable_income invalidates cached July MNO eligibility.
    sim_pa = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 3_400},
                    "medicaid_ltss_cost_of_care": {"2026-07": 3_000},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert bool(sim_pa.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])
    sim_pa.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", np.array([4_400.0])
    )
    assert not bool(sim_pa.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # 3 (P1 #4b): Direct Holder.set_input with string period must NOT erase explicit eligibility override.
    sim_ov = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "is_medicaid_ltss_income_eligible": {"2026-07": True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    sim_ov.get_holder("medicaid_ltss_countable_income").set_input(
        "2026-07", np.array([9_999.0])
    )
    assert bool(sim_ov.calculate("is_medicaid_ltss_income_eligible", "2026-07")[0])

    # 4 (P2 #1): Reported-income axis must NOT overwrite direct gross residual.
    sim_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 4_000.00},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_558.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "period": PERIOD,
                        "min": 140_441.96,
                        "max": 140_441.98,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(sim_ax.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]


def test_batch8_round4_regressions():
    """Verify Batch 8 Round-4 mutation regressions (static WY/VA checks live in baseline YAML)."""
    import numpy as np

    # (Static sparse WY gross & VA Aug assessment isolation moved to YAML Cases 86 and 41.)
    # 3 (P1 #8a): Post-build PA August medicaid_ltss_va_aid_and_attendance_income update must invalidate cached July eligibility.
    sim_pa_aa = Simulation(
        situation={
            "people": {
                "pa_p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                }
            },
            "marital_units": {"m": {"members": ["pa_p"]}},
            "households": {"h": {"members": ["pa_p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(sim_pa_aa.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_pa_aa.set_input(
        "medicaid_ltss_va_aid_and_attendance_income", "2026-08", np.array([500.0])
    )
    assert bool(sim_pa_aa.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # 4 (P1 #8b): Post-build VA va_medicaid_ltss_home_tax_assessed_value update must invalidate cached home equity.
    sim_va_he = Simulation(
        situation={
            "people": {
                "va_p": {
                    "va_medicaid_ltss_home_tax_assessed_value": {PERIOD: 752_000.0},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["va_p"]}},
            "households": {"h": {"members": ["va_p"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_va_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0])
    sim_va_he.set_input(
        "va_medicaid_ltss_home_tax_assessed_value", PERIOD, np.array([752_000.01])
    )
    assert not bool(
        sim_va_he.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0]
    )

    # 5 (P1 #9): Post-build correction to July gross must propagate to synthetically copied August slot.
    sim_pa_prop = Simulation(
        situation={
            "people": {
                "pa_a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_400},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000},
                },
                "pa_b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-08": 3_000},
                },
            },
            "marital_units": {"m1": {"members": ["pa_a"]}, "m2": {"members": ["pa_b"]}},
            "households": {
                "h1": {"members": ["pa_a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["pa_b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert bool(sim_pa_prop.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_pa_prop.set_input(
        "medicaid_ltss_reported_gross_unearned_income",
        PERIOD,
        np.array([3_500.0, 0.0]),
    )
    assert not bool(
        sim_pa_prop.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )

    # 6 (P2 #1): Canonical period string (month:2026-07:1) + parallel direct-gross axis + no July->Aug residual leak.
    sim_va_axis = Simulation(
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        PERIOD: "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {PERIOD: "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        PERIOD: 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        PERIOD: "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_gross_unearned_income": {"month:2026-07:1": 4_000},
                    "medicaid_ltss_cost_of_care": {
                        PERIOD: 3_558.06,
                        "2026-08": 131_558.07,
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_reported_gross_unearned_income",
                        "min": 132_000.01,
                        "max": 132_000.01,
                        "count": 2,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(sim_va_axis.calculate("is_medicaid_ltss_income_eligible", PERIOD)) == [
        True,
        True,
    ]
    assert list(
        sim_va_axis.calculate("is_medicaid_ltss_income_eligible", "2026-08")
    ) == [
        True,
        True,
    ]

    # 7 (P2 #2): Three-point VA tax-assessed home value axis preserves exact cents ($752,000.00..$752,000.02).
    sim_va_3pt = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "min": 752_000.00,
                        "max": 752_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(sim_va_3pt.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
        False,
    ]


def test_batch8_round5_regressions():
    """Verify Batch 8 Round-5 fixes: direct-gross axis isolation, axis period/perpendicular fixes, swept & branch/intermediate carry-forward, and reform preservation."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import Variable, Person, MONTH, USD

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #6): Direct-gross axis on B does not zero A's reported gross in WY.
    sim_dg = Simulation(
        situation={
            "people": {
                "a": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200},
                },
                "b": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WY"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_gross_unearned_income",
                        "index": 1,
                        "min": 2_500,
                        "max": 2_500,
                        "count": 1,
                        "period": "month:2026-07:1",
                    }
                ]
            ],
        }
    )
    elig_dg = sim_dg.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    del sim_dg
    assert [bool(elig_dg[0]), bool(elig_dg[1])] == [False, True]

    # 2 (P1 #7b): Perpendicular 3-point VA assessment axis x 1-point age axis does not crash and keeps exact cents.
    sim_perp = Simulation(
        situation={
            "people": {
                "p": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "min": 752_000.00,
                        "max": 752_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ],
                [
                    {
                        "name": "age",
                        "min": 70,
                        "max": 70,
                        "count": 1,
                        "period": YEAR,
                    }
                ],
            ],
        }
    )
    assert list(sim_perp.calculate("medicaid_ltss_home_equity_eligible", PERIOD)) == [
        True,
        False,
        False,
    ]
    del sim_perp

    # 3 (P1 #8a & #8b): Swept July VA assessment carries into August when unrelated B supplies August,
    # and post-build correction propagates across ALL replicated axis cells.
    sim_sw = Simulation(
        situation={
            "people": {
                "a": {
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                },
                "b": {
                    "va_medicaid_ltss_home_tax_assessed_value": {"2026-08": 500_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-08": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "va_medicaid_ltss_home_tax_assessed_value",
                        "index": 0,
                        "min": 752_000.00,
                        "max": 752_000.02,
                        "count": 3,
                        "period": PERIOD,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_sw.calculate("medicaid_ltss_home_equity_eligible", PERIOD)[0::2]
    ) == [
        True,
        False,
        False,
    ]
    assert list(
        sim_sw.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0::2]
    ) == [True, False, False]
    sim_sw.set_input(
        "va_medicaid_ltss_home_tax_assessed_value",
        PERIOD,
        np.array([752_100.0, 0.0, 752_100.0, 0.0, 752_100.0, 0.0]),
    )
    assert list(
        sim_sw.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0::2]
    ) == [False, False, False]
    del sim_sw

    # 4 (P1 #8c & #8d): Named-branch update propagates July -> August without mutating default branch,
    # and explicit August update propagates August -> synthesized September.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "va_medicaid_ltss_home_tax_assessed_value": {PERIOD: 752_000.0},
                    "medicaid_ltss_home_ownership_share": {PERIOD: 1.0},
                },
                "b": {
                    "va_medicaid_ltss_home_tax_assessed_value": {
                        "2026-08": 500_000.0,
                        "2026-09": 500_000.0,
                    },
                    "medicaid_ltss_home_ownership_share": {
                        "2026-08": 1.0,
                        "2026-09": 1.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert bool(sim_br.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    br = sim_br.get_branch("alt")
    br.set_input(
        "va_medicaid_ltss_home_tax_assessed_value",
        PERIOD,
        np.array([752_100.0, 0.0]),
    )
    assert not bool(br.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    del br
    assert bool(sim_br.calculate("medicaid_ltss_home_equity_eligible", "2026-08")[0])
    sim_br.set_input(
        "va_medicaid_ltss_home_tax_assessed_value",
        "2026-08",
        np.array([752_100.0, 500_000.0]),
    )
    assert not bool(
        sim_br.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0]
    )
    del sim_br

    # 5 (P1 #9a): Reformed direct gross variable keeps caller's explicit $2,500 input (not redirected away).
    class _WyGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD

                def formula(person, period, parameters):
                    return 3_200.0

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_ref1 = Simulation(
        reform=_WyGrossReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert bool(sim_ref1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_ref1

    # 6 (P1 #9b): Reformed QIT-adjusted income ($4,000) does NOT add stale residual from $132,000.02 reported gross.
    class _VaQitReform(Reform):
        def apply(self):
            class medicaid_ltss_qit_adjusted_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD

                def formula(person, period, parameters):
                    return 4_000.0

            self.update_variable(medicaid_ltss_qit_adjusted_unearned_income)

    sim_ref2 = Simulation(
        reform=_VaQitReform,
        situation={
            "people": {
                "p": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 132_000.02
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_558.06},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert bool(sim_ref2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch8_round6_regressions():
    """Guard all 8 P1 findings from Batch 8 Round-6 review."""
    from policyengine_core.reforms import Reform
    from policyengine_us.model_api import MONTH, USD, Person, Variable

    YEAR = 2026
    PERIOD = "2026-07"

    # 1 (P1 #1): VA birthday handling does not cross households when an unrelated
    # person supplies age while the ICF/IID applicant supplies birth_year/month/day.
    va_solo = {
        "people": {
            "a": {
                "birth_year": {YEAR: 2005},
                "social_security_birth_month": {YEAR: 8},
                "social_security_birth_day": {YEAR: 15},
                "va_medicaid_ltss_is_icf_iid": {"2026-08": True},
                "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
            }
        },
        "marital_units": {"m1": {"members": ["a"]}},
        "households": {"h1": {"members": ["a"], "state_code": {YEAR: "VA"}}},
    }
    va_mixed = {
        "people": {
            **va_solo["people"],
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
        },
    }
    assert (
        Simulation(situation=va_solo)
        .calculate("medicaid_ltss_financial_pathway", "2026-08")
        .decode_to_str()[0]
        == Simulation(situation=va_mixed)
        .calculate("medicaid_ltss_financial_pathway", "2026-08")
        .decode_to_str()[0]
        == "SPECIAL_INCOME"
    )

    # 2 (P1 #4): PA does not mix student calculations across different budget windows
    # (verifies BOTH rows: [True, False]).
    sim_pa_two_win = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 3_000.0,
                        "2026-07": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 400.0},
                    "pa_medicaid_ltss_mno_budget_start_offset": {"2026-07": 0},
                },
                "b": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 3_000.0,
                        "2026-07": 3_000.0,
                    },
                    "medicaid_ltss_cost_of_care": {"2026-07": 400.0},
                    "pa_medicaid_ltss_mno_budget_start_offset": {"2026-07": 3},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    pa_win_res = list(
        sim_pa_two_win.calculate("is_medicaid_ltss_income_eligible", "2026-07").astype(
            bool
        )
    )
    del sim_pa_two_win
    assert pa_win_res == [True, False]

    # 3 (P1 #6): New branch inherits parent's updated August carry-forward for September.
    sim_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 700_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-09": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    sim_br.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [751_000.0, 700_000.0]
    )
    br_child = sim_br.get_branch("child_edit_jul")
    del sim_br
    br_child.set_input(
        "medicaid_ltss_home_market_value", "2026-07", [752_100.0, 700_000.0]
    )
    assert bool(br_child.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0])
    del br_child

    # 7 (P1 #7): WY QIT precision works in both directions:
    # (a) reform setting gross to $265,126 does NOT inherit stale -$0.01 reported residual;
    # (b) direct post-build set_input of $265,125.99 preserves -$0.01 residual.
    class _WyGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 265_126.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_wy_ref = Simulation(
        reform=_WyGrossReform,
        situation={
            "people": {
                "w": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 265_125.99
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["w"]}},
            "households": {"h1": {"members": ["w"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert not bool(sim_wy_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_wy_ref

    sim_wy_post = Simulation(
        situation={
            "people": {
                "w": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["w"]}},
            "households": {"h1": {"members": ["w"], "state_code": {YEAR: "WY"}}},
        }
    )
    sim_wy_post.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [265_125.99])
    assert bool(sim_wy_post.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_wy_post

    # 8 (P1 #8): Countable-income inputs do not bypass reforms (June-ended formula OR
    # post-build write followed by delete_arrays).
    class _CiJuneEndedReform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                end = "2026-06-30"

            self.update_variable(medicaid_ltss_countable_income)

    sim_ci_end = Simulation(
        reform=_CiJuneEndedReform,
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 3_200.0},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert float(
        sim_ci_end.calculate("medicaid_ltss_countable_income_override", PERIOD)[0]
    ) == pytest.approx(-1.0)
    del sim_ci_end

    class _CiFixed3200Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 3_200.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_ci_del = Simulation(
        reform=_CiFixed3200Reform,
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        },
    )
    sim_ci_del.set_input("medicaid_ltss_countable_income", PERIOD, [2_500.0])
    sim_ci_del.get_holder("medicaid_ltss_countable_income").delete_arrays(PERIOD)
    assert (
        sim_ci_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )


def test_batch8_round7_regressions():
    """Verify Batch 8 Round-7 Core, mutation, branch, and reform invariants."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (VA prior-year birth_year test migrated to medicaid_ltss_financial_pathway.yaml)

    # 2 (P1 #6): Child forked BEFORE parent's August edit retains July->Sept carry-forward
    # independently of parent's post-fork mutation.
    sim_iso = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 700_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-09": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    br_before = sim_iso.get_branch("forked_before_aug")
    sim_iso.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [750_000.0, 700_000.0]
    )
    br_before.set_input(
        "medicaid_ltss_home_market_value", "2026-07", [752_100.0, 700_000.0]
    )
    assert not bool(
        br_before.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0]
    )
    del br_before
    assert bool(sim_iso.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0])
    del sim_iso

    # 3 (P1 #7): Direct $265,125.99 WY input retains -$0.01 residual even when a
    # gross-income reform is active -> $2,981.99 <= $2,982 passes.
    class _WyGrossReform2(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_wy_both = Simulation(
        reform=_WyGrossReform2,
        situation={
            "people": {
                "w": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 265_125.99},
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["w"]}},
            "households": {"h1": {"members": ["w"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert bool(sim_wy_both.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_wy_both

    # 4 (P1 #8 & #9): Editing July care cost preserves submitted countable-income override;
    # full delete_arrays() clears stale pathway cache.
    sim_inv = Simulation(
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_countable_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_800.0},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        sim_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    sim_inv.set_input("medicaid_ltss_cost_of_care", PERIOD, [2_900.0])
    assert (
        sim_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    sim_inv.get_holder("medicaid_ltss_countable_income").delete_arrays()
    assert (
        sim_inv.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    del sim_inv

    # 5 (P1 #10): VA spenddown honors active countable-income reform even when reported gross > 0.
    class _Ci4500Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula_2026_01_01(person, period, parameters):
                    return np.full(person.count, 4_500.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_va_ref = Simulation(
        reform=_Ci4500Reform,
        situation={
            "people": {
                "v": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_200.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["v"]}},
            "households": {"h1": {"members": ["v"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert not bool(sim_va_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_va_ref

    # 6 (P1 #11): Future Jan 2027 reform does NOT disable July 2026 sparse redirection.
    class _CiFuture2027Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, 9_999.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_fut = Simulation(
        reform=_CiFuture2027Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_fut.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]


def test_batch8_round8_regressions():
    """Verify all 8 Batch 8 Round-8 P1 fixes and P2 #2 WY direct-gross precision isolation."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # 1 (P1 #1): PA monthly ssi inputs consume student cap; VA explicit prior attendance consumes student cap.
    pa_ssi_months = {f"2026-{m:02d}": 100.0 for m in range(1, 6)}
    pa_earn_months = {f"2026-{m:02d}": 2_410.0 for m in range(1, 6)}
    pa_earn_months["2026-07"] = 2_410.0
    pa_att_months = {f"2026-{m:02d}": True for m in range(1, 8)}
    pa_ssi_sim = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 19},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi": pa_ssi_months,
                    "medicaid_ltss_is_ssi_regularly_attending_student": pa_att_months,
                    "medicaid_ltss_reported_gross_earned_income": pa_earn_months,
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 1_800.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert (
        bool(pa_ssi_sim.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    del pa_ssi_sim

    # 2 (P1 #2 / R19 P1 #1): PA 10-year-old elementary student does NOT get grade 7-12
    # federal SSI student exclusion via fallback, whereas VA approved SPA VA-24-0004 § C
    # grants the 100% earned-income disregard to any medically needy child < 19 who is
    # a student (and denies it when is_full_time_student is False).
    va_pa_elem = Simulation(
        situation={
            "people": {
                "pa_elem": {
                    "age": {YEAR: 10},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 500.0},
                },
                "va_nonstudent": {
                    "age": {YEAR: 10},
                    "is_full_time_student": {YEAR: False},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 500.0},
                },
                "va_student": {
                    "age": {YEAR: 10},
                    "is_full_time_student": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["pa_elem"]},
                "m2": {"members": ["va_nonstudent"]},
                "m3": {"members": ["va_student"]},
            },
            "households": {
                "h1": {"members": ["pa_elem"], "state_code": {YEAR: "PA"}},
                "h2": {
                    "members": ["va_nonstudent", "va_student"],
                    "state_code": {YEAR: "VA"},
                },
            },
        }
    )
    assert list(
        va_pa_elem.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False, True]
    del va_pa_elem

    # 3 (P1 #3): VA under-18 applicant with community spouse is exempt from resource test.
    va_u18_cs = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 17},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 250_000.0},
                },
                "b": {
                    "age": {YEAR: 17},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_500.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 250_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        va_u18_cs.calculate("medicaid_ltss_csra_resource_eligible", PERIOD).astype(bool)
    ) == [True, True]
    del va_u18_cs

    # 4 (P1 #4): IRWE age check honors supplied birth_year (1950 -> 75 >= 65 -> no IRWE without prior receipt).
    va_irwe_by = Simulation(
        situation={
            "people": {
                "a": {
                    "birth_year": {YEAR: 1950},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_earned_income": {"2026-01": 3_000.0},
                    "medicaid_ltss_impairment_related_work_expenses": {
                        "2026-01": 200.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-01": 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        float(
            va_irwe_by.calculate(
                "medicaid_ltss_excluded_impairment_related_work_expenses", "2026-01"
            )[0]
        )
        == 0.0
    )
    assert (
        bool(va_irwe_by.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
        is False
    )
    del va_irwe_by

    # 5 (P1 #5): Full deletion in child branch clears inherited cached pathway.
    br_parent = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert (
        br_parent.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    br_child = br_parent.get_branch("child_del")
    del br_parent
    br_child.delete_arrays("medicaid_ltss_countable_income")
    assert (
        br_child.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    del br_child

    # 6 (P1 #6): Direct clone preserves carry-forward edits cleanly (no overwrite of explicit September).
    clone_src = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 500_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    clone_src.set_input(
        "medicaid_ltss_home_market_value", "2026-09", [700_000.0, 500_000.0]
    )
    cloned = clone_src.clone()
    del clone_src
    cloned.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [900_000.0, 500_000.0]
    )
    assert (
        bool(cloned.calculate("medicaid_ltss_home_equity_eligible", "2026-09")[0])
        is True
    )

    # 7 (P1 #7): Sparse gross/countable income under active reform preserves other row's formula;
    # future 2027 countable-income axis does NOT disable July 2026 sparse redirection.
    class _WyGross5000Reform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $5,000 gross"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    wy_mix_ref = Simulation(
        reform=_WyGross5000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 2_500.0},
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
                "h1": {"members": ["a"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "WY"}},
            },
        },
    )
    assert list(
        wy_mix_ref.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del wy_mix_ref

    va_fut_ax = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 5_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA", "2027": "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA", "2027": "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "count": 2,
                        "period": "2027-07",
                    }
                ]
            ],
        }
    )
    assert list(
        va_fut_ax.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == [
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
        "SPECIAL_INCOME",
        "INSTITUTIONAL_MEDICALLY_NEEDY",
    ]
    del va_fut_ax

    # 8 (P1 #8): VA branch formula reform on countable_income governs pathway selection too.
    va_base = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )

    class _VaCi4500Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $4,500 CI"

                def formula(person, period, parameters):
                    return np.full(person.count, 4_500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    va_br = va_base.get_branch("ci_4500")
    va_br.tax_benefit_system = _VaCi4500Reform(va_base.tax_benefit_system.clone())
    del va_base
    assert (
        va_br.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    del va_br

    # P2 #2: WY direct gross $265,126.00 does NOT inherit override's -$0.01 precision residual.
    wy_prec = Simulation(
        reform=_WyGross5000Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 265_126.00},
                    "medicaid_ltss_gross_unearned_income_override": {
                        PERIOD: 265_125.99
                    },
                    "medicaid_ltss_unearned_income_deposited_to_qit": {
                        PERIOD: 262_144.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WY"}}},
        },
    )
    assert (
        bool(wy_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is False
    )


def test_batch8_round9_regressions():
    """Verify all 11 Batch 8 Round-9 fixes (8 P1 + 3 P2)."""
    from policyengine_core.periods import MONTH
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: One VA applicant's explicit False on prior_month_student_exclusion_eligible
    # does NOT suppress another applicant's prior-month student-cap consumption.
    sim_stu = Simulation(
        situation={
            "people": {
                "explicit_false": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_ssi_regularly_attending_student": {
                        "2026-01": True,
                        "2026-02": True,
                        "2026-03": True,
                        "2026-04": True,
                        "2026-05": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_prior_month_student_exclusion_eligible": {
                        "2026-01": False,
                        "2026-02": False,
                        "2026-03": False,
                        "2026-04": False,
                        "2026-05": False,
                    },
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 2_410.0,
                        PERIOD: 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 200.0},
                },
                "omitted_flag": {
                    "age": {YEAR: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_is_ssi_regularly_attending_student": {
                        "2026-01": True,
                        "2026-02": True,
                        "2026-03": True,
                        "2026-04": True,
                        "2026-05": True,
                        PERIOD: True,
                    },
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 2_410.0,
                        PERIOD: 3_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 200.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["explicit_false"]},
                "m2": {"members": ["omitted_flag"]},
            },
            "households": {
                "h1": {"members": ["explicit_false"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["omitted_flag"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    stu_elig = sim_stu.calculate("is_medicaid_ltss_income_eligible", PERIOD)
    del sim_stu
    # explicit_false has full $2,410 July exclusion -> (3500-2410-85)/2 = 502.50 - 200 = 302.50 <= 421.94 -> True
    # omitted_flag exhausted $9,730 annual cap in Jan-May -> (3500-85)/2 = 1707.50 - 200 = 1507.50 > 421.94 -> False
    assert bool(stu_elig[0]) is True
    assert bool(stu_elig[1]) is False

    # P1 #2: Adding PA monthly SSI via set_input invalidates cached July eligibility.
    sim_pa_ssi = Simulation(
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
                    "medicaid_ltss_reported_gross_earned_income": {
                        "2026-01": 2_410.0,
                        "2026-02": 2_410.0,
                        "2026-03": 2_410.0,
                        "2026-04": 2_410.0,
                        "2026-05": 2_410.0,
                        PERIOD: 5_500.0,
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 100.0},
                    "pa_medicaid_ltss_mno_budget_months": {PERIOD: 1},
                    "pa_medicaid_ltss_mno_shortened_budget_permitted": {PERIOD: True},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert (
        bool(sim_pa_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is True
    )
    for pm in ("2026-01", "2026-02", "2026-03", "2026-04", "2026-05"):
        sim_pa_ssi.set_input("ssi", pm, [100.0])
    assert (
        bool(sim_pa_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )
    del sim_pa_ssi

    # P1 #3: One applicant's explicit age=40 does NOT disable another applicant's birth_year=1950 for IRWE.
    sim_irwe = Simulation(
        situation={
            "people": {
                "young": {
                    "age": {YEAR: 40},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 500.0},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 200.0},
                },
                "elder_by": {
                    "birth_year": {YEAR: 1950},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 500.0},
                    "medicaid_ltss_impairment_related_work_expenses": {PERIOD: 200.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["young"]},
                "m2": {"members": ["elder_by"]},
            },
            "households": {
                "h1": {"members": ["young"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["elder_by"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    irwe_vals = sim_irwe.calculate(
        "medicaid_ltss_excluded_impairment_related_work_expenses", PERIOD
    )
    del sim_irwe
    assert np.isclose(float(irwe_vals[0]), 200.0)
    assert np.isclose(float(irwe_vals[1]), 0.0)

    # P1 #4: Reopening an existing named branch does NOT reset its carry-forward metadata.
    sim_reopen = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_home_market_value": {"2026-07": 750_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-07": 1.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-09": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-09": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-09": 1},
                    "medicaid_ltss_home_market_value": {"2026-09": 700_000.0},
                    "medicaid_ltss_home_ownership_share": {"2026-09": 1.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    b1 = sim_reopen.get_branch("b1")
    # Explicit Sept write detaches Sept from July/Aug carry-forward on b1.
    b1.set_input("medicaid_ltss_home_market_value", "2026-09", [700_000.0, 700_000.0])
    del b1
    # Reopen b1 via get_branch("b1") and update August -> MUST NOT overwrite Sept $700,000!
    b1_again = sim_reopen.get_branch("b1")
    del sim_reopen
    b1_again.set_input(
        "medicaid_ltss_home_market_value", "2026-08", [900_000.0, 700_000.0]
    )
    assert np.isclose(
        float(b1_again.calculate("medicaid_ltss_home_market_value", "2026-09")[0]),
        700_000.0,
    )
    del b1_again

    # P1 #5: Branch-local holder deletion on child does NOT erase inherited parent companion override.
    sim_del_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    child_del = sim_del_br.get_branch("child_del")
    del sim_del_br
    child_del.set_input("medicaid_ltss_countable_income", PERIOD, [2_000.0])
    assert (
        child_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    # Delete ONLY child_del's branch-local countable-income entry -> falls back to inherited $4,000!
    child_del.get_holder("medicaid_ltss_countable_income").delete_arrays(
        PERIOD, branch_name="child_del"
    )
    assert (
        child_del.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "INSTITUTIONAL_MEDICALLY_NEEDY"
    )
    del child_del

    # P1 #6: Income axes do NOT zero unswept applicants (with or without reform).
    class _WyGross5000(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $5,000"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    sim_wy_ax = Simulation(
        reform=_WyGross5000,
        situation={
            "people": {
                "swept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "unswept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["swept"]},
                "m2": {"members": ["unswept"]},
            },
            "households": {
                "h1": {"members": ["swept"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["unswept"], "state_code": {YEAR: "WY"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_gross_unearned_income",
                        "period": PERIOD,
                        "index": 0,
                        "min": 2_000.0,
                        "max": 2_500.0,
                        "count": 2,
                    }
                ]
            ],
        },
    )
    wy_ax_vals = list(
        sim_wy_ax.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    )
    del sim_wy_ax
    assert np.allclose(wy_ax_vals, [2_000.0, 5_000.0, 2_500.0, 5_000.0])

    # Same-month VA countable-income axis WITHOUT reform keeps unswept applicant's $3,500 income!
    sim_va_ax = Simulation(
        situation={
            "people": {
                "swept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "unswept": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["swept"]},
                "m2": {"members": ["unswept"]},
            },
            "households": {
                "h1": {"members": ["swept"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["unswept"], "state_code": {YEAR: "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_countable_income",
                        "period": PERIOD,
                        "index": 0,
                        "min": 2_000.0,
                        "max": 2_500.0,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    va_ax_vals = list(sim_va_ax.calculate("medicaid_ltss_countable_income", PERIOD))
    del sim_va_ax
    assert np.allclose(va_ax_vals, [2_000.0, 3_500.0, 2_500.0, 3_500.0])

    # P1 #7: Sparse reform fallback respects defined_for and gov.abolitions.
    class _WyDefinedForReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                defined_for = "is_blind"
                label = "Blind-only $5,000"

                def formula(person, period, parameters):
                    return np.full(person.count, 5_000.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_gross_unearned_income)

    sim_df = Simulation(
        reform=_WyDefinedForReform,
        situation={
            "people": {
                "supplied": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "omitted_not_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "omitted_blind": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_blind": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["supplied"]},
                "m2": {"members": ["omitted_not_blind"]},
                "m3": {"members": ["omitted_blind"]},
            },
            "households": {
                "h1": {"members": ["supplied"], "state_code": {YEAR: "WY"}},
                "h2": {"members": ["omitted_not_blind"], "state_code": {YEAR: "WY"}},
                "h3": {"members": ["omitted_blind"], "state_code": {YEAR: "WY"}},
            },
        },
    )
    df_vals = list(sim_df.calculate("medicaid_ltss_gross_unearned_income", PERIOD))
    del sim_df
    assert np.allclose(df_vals, [2_000.0, 0.0, 5_000.0])

    # P1 #8: Pathway and special-income eligibility BOTH honor countable-income reform
    # lowering inherited $4,500 override to $2,500.
    class _VaCi2500Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $2,500 CI"

                def formula(person, period, parameters):
                    return np.full(person.count, 2_500.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_countable_income)

    va_hi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 4_500.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    va_low_br = va_hi.get_branch("ci_2500")
    va_low_br.tax_benefit_system = _VaCi2500Reform(va_hi.tax_benefit_system.clone())
    del va_hi
    assert (
        va_low_br.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert (
        bool(va_low_br.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]) is True
    )
    del va_low_br

    # P2 #2: VA spenddown reads direct gross precision residual for $131,072.01 (Jan Group I limit $410.05).
    sim_va_dir_g = Simulation(
        reform=_WyGross5000,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_gross_unearned_income": {"2026-01": 131_072.01},
                    "medicaid_ltss_cost_of_care": {"2026-01": 130_641.96},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        },
    )
    # $131,072.01 - $20 - $130,641.96 = $410.05 <= $410.05 -> True!
    assert (
        bool(sim_va_dir_g.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
        is True
    )
    del sim_va_dir_g

    # P2 #3: Direct countable income and unused override have separate precision residuals.
    sim_va_ci_sep = Simulation(
        reform=_VaCi2500Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 265_126.00},
                    "medicaid_ltss_countable_income_override": {PERIOD: 265_125.99},
                    "medicaid_ltss_cost_of_care": {PERIOD: 264_684.05},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        },
    )
    # $265,126.00 - $20 - $264,684.05 = $421.95 > $421.94 (July VA Group I limit) -> False!
    assert (
        bool(sim_va_ci_sep.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
        is False
    )


def test_batch8_round10_regressions():
    """Verify all 5 Batch 8 Round-10 fixes (SSI source mutation/deletion, child deletion preserving inherited sparse reform mask, age=0 at construction, aliased person dict on axis, explicit QIT-adjusted income vs gross residual)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.entities import Person
    from policyengine_us.model_api import MONTH, USD

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Editing & deleting annual ssi_unearned_income refreshes cached WY December LTSS result.
    sim_wy_ssi = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-12": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-12": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-12": 1},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "WY"}}},
        }
    )
    assert float(
        sim_wy_ssi.calculate("medicaid_ltss_gross_unearned_income", "2026-12")[0]
    ) == pytest.approx(0.0)
    assert bool(sim_wy_ssi.calculate("is_medicaid_ltss_income_eligible", "2026-12")[0])
    sim_wy_ssi.set_input("ssi_unearned_income", YEAR, [48_000.0])
    assert float(
        sim_wy_ssi.calculate("medicaid_ltss_gross_unearned_income", "2026-12")[0]
    ) == pytest.approx(4_000.0)
    assert not bool(
        sim_wy_ssi.calculate("is_medicaid_ltss_income_eligible", "2026-12")[0]
    )
    sim_wy_ssi.get_holder("ssi_unearned_income").delete_arrays(YEAR)
    assert float(
        sim_wy_ssi.calculate("medicaid_ltss_gross_unearned_income", "2026-12")[0]
    ) == pytest.approx(0.0)
    assert bool(sim_wy_ssi.calculate("is_medicaid_ltss_income_eligible", "2026-12")[0])
    del sim_wy_ssi

    # P1 #2: Child-local delete_arrays() & month-specific delete after dense child write preserve parent's sparse reform mask.
    class _VaCi4800Reform(Reform):
        def apply(self):
            class medicaid_ltss_countable_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Reformed countable income"

                def formula(person, period, parameters):
                    return np.full(person.count, 4_800.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_countable_income)

    sim_par = Simulation(
        reform=_VaCi4800Reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 2_200.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h1": {"members": ["a", "b"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert list(
        sim_par.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([2_200.0, 4_800.0])
    child1 = sim_par.get_branch("b8_r10_c1")
    child1.get_holder("medicaid_ltss_countable_income").delete_arrays(
        branch_name="b8_r10_c1"
    )
    assert list(
        child1.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([2_200.0, 4_800.0])
    assert list(
        child1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "INSTITUTIONAL_MEDICALLY_NEEDY"]
    del child1

    child2 = sim_par.get_branch("b8_r10_c2")
    del sim_par
    child2.set_input("medicaid_ltss_countable_income", PERIOD, [1_000.0, 1_000.0])
    assert list(
        child2.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([1_000.0, 1_000.0])
    child2.get_holder("medicaid_ltss_countable_income").delete_arrays(
        PERIOD, branch_name="b8_r10_c2"
    )
    assert list(
        child2.calculate("medicaid_ltss_countable_income", PERIOD)
    ) == pytest.approx([2_200.0, 4_800.0])
    del child2

    # P1 #3: Explicit age=0 at construction with LTSS inputs added via set_input -> SPECIAL_INCOME.
    sim_age0 = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 0}, "is_ssi_aged_blind_disabled": {YEAR: True}}
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    sim_age0.set_input("medicaid_ltss_setting", "2026-01", ["INSTITUTIONAL"])
    sim_age0.set_input("medicaid_ltss_waiver", "2026-01", ["NONE"])
    sim_age0.set_input(
        "medicaid_ltss_non_delaware_assistance_unit_size", "2026-01", [1]
    )
    assert (
        sim_age0.calculate(
            "medicaid_ltss_financial_pathway", "2026-01"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    del sim_age0

    # P2 #1: Reusing the same person dict across two people does not alias student-axis markers.
    shared_p = {
        "age": {YEAR: 20},
        "is_ssi_aged_blind_disabled": {YEAR: True},
        "meets_ssi_disability_criteria": {YEAR: True},
        "is_full_time_student": {YEAR: True},
        "medicaid_ltss_is_ssi_regularly_attending_student": {
            "2026-01": True,
            "2026-02": True,
            "2026-03": True,
            "2026-04": True,
            "2026-05": True,
        },
        "medicaid_ltss_setting": {"2026-05": "INSTITUTIONAL"},
        "medicaid_ltss_waiver": {"2026-05": "NONE"},
        "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-05": 1},
        "medicaid_ltss_reported_gross_earned_income": {
            "2026-01": 2_410.0,
            "2026-02": 2_410.0,
            "2026-03": 2_410.0,
            "2026-04": 2_410.0,
            "2026-05": 3_200.0,
        },
        "medicaid_ltss_cost_of_care": {"2026-05": 20.0},
    }
    sim_alias = Simulation(
        situation={
            "people": {"a": shared_p, "b": shared_p},
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_prior_month_student_exclusion_eligible",
                        "period": "2026-01",
                        "index": 0,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    # Only person a's Jan prior-month flag is swept (False -> True, True -> False);
    # person b keeps omitted default (all 4 prior months count -> False in both cells).
    elig_alias = [
        bool(x)
        for x in sim_alias.calculate("is_medicaid_ltss_income_eligible", "2026-05")
    ]
    del sim_alias
    assert elig_alias == [True, False, False, False]

    # P2 #2: Gross-income residual does not alter explicitly supplied QIT-adjusted income.
    sim_va_qit_exp = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_gross_unearned_income": {"2026-01": 262_144.01},
                    "medicaid_ltss_qit_adjusted_unearned_income": {
                        "2026-01": 262_144.00
                    },
                    "medicaid_ltss_cost_of_care": {"2026-01": 261_713.95},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    # $262,144.00 - $20 - $261,713.95 = $410.05 <= $410.05 -> True!
    assert (
        bool(sim_va_qit_exp.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
        is True
    )


def test_batch8_round11_regressions():
    """Verify all 4 Batch 8 Round-11 findings (nested-branch & containing-year delete_arrays sparse-mask inheritance, sparse QIT-adjusted override isolation, PA SSI-method interest exclusion, and non-LTSS age-marker zero cache eviction)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1a: Deleting a leaf override on a nested branch inherits immediate parent's
    # dense [1040, 1060] rather than applying grandparent's sparse mask.
    class _ReformedGrossUnearned(Variable):
        def formula(person, period, parameters):
            return person("medicaid_ltss_reported_gross_unearned_income", period) + 50.0

    class _ReformGross(Reform):
        def apply(self):
            self.update_variable(_ReformedGrossUnearned)

    _ReformedGrossUnearned.__name__ = "medicaid_ltss_gross_unearned_income"
    sim_nested = Simulation(
        reform=_ReformGross,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_800.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_800.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_nested.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    parent_br = sim_nested.get_branch("parent_dense")
    parent_br.set_input(
        "medicaid_ltss_gross_unearned_income", PERIOD, [1_040.0, 1_060.0]
    )
    assert list(
        parent_br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_040.0, 1_060.0])
    leaf_br = parent_br.get_branch("leaf_override")
    del parent_br
    leaf_br.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [2_000.0, 2_100.0])
    assert list(
        leaf_br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([2_000.0, 2_100.0])
    leaf_br.get_holder("medicaid_ltss_gross_unearned_income").delete_arrays(
        PERIOD, branch_name=leaf_br.branch_name
    )
    assert list(
        leaf_br.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_040.0, 1_060.0])
    del leaf_br

    # P1 #1b: Deleting by containing YEAR on a child branch restores parent's sparse fallback.
    sparse_child = sim_nested.get_branch("sparse_child_yr_del")
    del sim_nested
    sparse_child.set_input(
        "medicaid_ltss_gross_unearned_income", PERIOD, [2_000.0, 2_100.0]
    )
    assert list(
        sparse_child.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([2_000.0, 2_100.0])
    sparse_child.get_holder("medicaid_ltss_gross_unearned_income").delete_arrays(
        YEAR, branch_name=sparse_child.branch_name
    )
    assert list(
        sparse_child.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    del sparse_child

    # P1 #2: Sparse QIT-adjusted unearned income for Applicant 0 does NOT zero Applicant 1's income.
    sim_qit_sparse = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        sim_qit_sparse.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [True, False]
    del sim_qit_sparse

    # P2 #1: Household with ONLY explicit age marker and NO LTSS calculation never evicts unrelated caches.
    sim_non_ltss = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 40},
                    "employment_income": {YEAR: 50_000.0},
                }
            },
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "CA"}}},
        }
    )
    agi_h = sim_non_ltss.get_holder("adjusted_gross_income")
    sim_non_ltss.calculate("adjusted_gross_income", YEAR)
    assert agi_h.get_array(YEAR) is not None
    # Mutating an unrelated input (e.g. state_code) must NOT evict adjusted_gross_income via LTSS hooks.
    sim_non_ltss.set_input("medicaid_ltss_home_market_value", PERIOD, [100_000.0])
    del sim_non_ltss
    assert agi_h.get_array(YEAR) is not None


def test_batch8_round12_regressions():
    """Verify Batch 8 Round-12 Core/mutation/dump-restore/precision fixes (P1 #1 branch-time
    sparse mask snapshot, P1 #2 annual-aggregate invalidation preserving monthly inputs,
    P1 #3 deleting source month undoes synthesized carry-forward, P1 #4 sparse QIT dump/restore
    row isolation, P1 #10 direct gross set_input residual update, and P2 #1 child-only LTSS
    not triggering root AGI eviction)."""
    from policyengine_core.reforms import Reform
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_us.model_api import MONTH, Person, Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Child deletion after a post-branch parent dense write restores the child's
    # branch-time snapshot of parent's original sparse mask [1000, 4850] -> [True, False].
    class _VaGrossReform(Reform):
        def apply(self):
            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return np.full(person.count, 4_850.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_p1 = Simulation(
        reform=_VaGrossReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_p1.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    ch_p1 = sim_p1.get_branch("b8_r12_ch")
    ch_p1.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [2_000.0, 2_000.0])
    # Post-branch dense write on parent must NOT corrupt child's branch-time snapshot.
    sim_p1.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [2_500.0, 2_500.0])
    del sim_p1
    ch_p1.get_holder("medicaid_ltss_gross_unearned_income").delete_arrays(
        YEAR, branch_name="b8_r12_ch"
    )
    assert list(
        ch_p1.calculate("medicaid_ltss_gross_unearned_income", PERIOD)
    ) == pytest.approx([1_000.0, 4_850.0])
    assert list(
        ch_p1.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del ch_p1

    # P1 #2: Caching an annual aggregate over 12 monthly $4,000 reports and deleting an
    # unrelated July home-value input must NOT delete the supplied July monthly income report.
    sim_p2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        f"2026-{m:02d}": 4_000.0 for m in range(1, 13)
                    },
                    "medicaid_ltss_home_market_value": {PERIOD: 100_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert not bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert float(
        sim_p2.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)[0]
    ) == pytest.approx(48_000.0)
    sim_p2.get_holder("medicaid_ltss_home_market_value").delete_arrays(PERIOD)
    assert float(
        sim_p2.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[0]
    ) == pytest.approx(4_000.0)
    assert not bool(sim_p2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_p2

    # P1 #3: Deleting applicant A's July $4,000 source report clears A's synthesized August carry-forward.
    sim_p3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        sim_p3.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True]
    sim_p3.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-07"
    )
    assert list(
        sim_p3.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [True, True]
    del sim_p3

    # P1 #4: Sparse QIT-adjusted override retains row isolation across Core dump_simulation + restore_simulation.
    import tempfile

    sim_p4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_qit_adjusted_unearned_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    assert list(
        sim_p4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    with tempfile.TemporaryDirectory() as td:
        for pop in sim_p4.populations.values():
            for vn, hh in list(getattr(pop, "_holders", {}).items()):
                if getattr(hh.variable, "value_type", None) is str:
                    hh.delete_arrays()
        dump_simulation(sim_p4, td)
        rest_p4 = restore_simulation(td, sim_p4.tax_benefit_system)
        rest_p4.get_holder("is_medicaid_ltss_income_eligible").delete_arrays(PERIOD)
        assert list(
            rest_p4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
        ) == [True, False]
    del sim_p4

    # P1 #10: Direct set_input update on medicaid_ltss_gross_unearned_income updates override residual.
    sim_p10 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_gross_unearned_income": {PERIOD: 200_000.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 199_558.07},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_p10.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    sim_p10.set_input("medicaid_ltss_gross_unearned_income", PERIOD, [200_000.02])
    assert not bool(sim_p10.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_p10

    # P2 #1: Child-only LTSS calculation does NOT cause a root write to evict root AGI cache.
    sim_root = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 50_000.0},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "CA"}}},
        }
    )
    root_agi_h = sim_root.get_holder("adjusted_gross_income")
    sim_root.calculate("adjusted_gross_income", YEAR)
    assert root_agi_h.get_array(YEAR) is not None
    ch_ltss = sim_root.get_branch("child_ltss_only")
    ch_ltss.calculate("medicaid_ltss_financial_pathway", PERIOD)
    del ch_ltss
    sim_root.set_input("medicaid_ltss_home_market_value", PERIOD, [100_000.0])
    del sim_root
    assert root_agi_h.get_array(YEAR) is not None


def test_batch8_round13_regressions():
    """Verify Batch 8 Round-13 disk-eviction, branch/restore carry-forward delete,
    sparse PA gross reform interest isolation, and ssi_unearned_income precedence."""
    import errno
    import tempfile

    from policyengine_core.reforms import Reform
    from policyengine_core.tools.simulation_dumper import (
        dump_simulation,
        restore_simulation,
    )
    from policyengine_us.model_api import MONTH, Person, Variable

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Disk-backed ENOSPC during annual cache eviction must NOT delete July monthly input.
    with tempfile.TemporaryDirectory() as td_disk:
        sim_disk = Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                        "medicaid_ltss_reported_gross_unearned_income": {
                            f"2026-{m:02d}": 4_000.0 for m in range(1, 13)
                        },
                        "medicaid_ltss_home_market_value": {PERIOD: 100_000.0},
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
            }
        )
        # Switch holder to genuine Core OnDiskStorage and cache annual aggregate.
        from policyengine_core import periods as pe_periods
        from policyengine_core.data_storage import OnDiskStorage

        inc_h = sim_disk.get_holder("medicaid_ltss_reported_gross_unearned_income")
        inc_h._disk_storage = OnDiskStorage(td_disk)
        assert float(
            sim_disk.calculate("medicaid_ltss_reported_gross_unearned_income", YEAR)[0]
        ) == pytest.approx(48_000.0)
        # Put BOTH annual cache AND July input onto disk storage (removing July
        # from memory storage) and inject ENOSPC on any disk put while evicting.
        july_p = pe_periods.period(PERIOD)
        july_arr = inc_h.get_array(july_p, branch_name="default").copy()
        inc_h._disk_storage.put(
            july_arr,
            july_p,
            branch_name="default",
            derived=False,
        )
        if getattr(inc_h, "_memory_storage", None) is not None:
            inc_h._memory_storage.delete(july_p, branch_name="default")
        inc_h._disk_storage.put(
            np.array([48_000.0], dtype=np.float32),
            pe_periods.period(YEAR),
            branch_name="default",
            derived=True,
        )
        orig_put = inc_h._disk_storage.put
        assert orig_put is not None

        def _fail_enospc(*args, **kwargs):
            raise OSError(errno.ENOSPC, "No space left on device")

        inc_h._disk_storage.put = _fail_enospc
        try:
            sim_disk.get_holder("medicaid_ltss_home_market_value").delete_arrays(PERIOD)
        finally:
            inc_h._disk_storage.put = orig_put
        assert float(
            sim_disk.calculate("medicaid_ltss_reported_gross_unearned_income", PERIOD)[
                0
            ]
        ) == pytest.approx(4_000.0)
        assert not bool(
            sim_disk.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
        )

    # P1 #2a & #2b: Branch-local delete restores inherited July $4,000 in August;
    # dump+restore delete of July clears stale $4,000 in August.
    sit_cf = {
        "people": {
            "a": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "va_medicaid_ltss_locality_group": {
                    "2026-07": "GROUP_I",
                    "2026-08": "GROUP_I",
                },
                "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 4_000.0},
            },
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "va_medicaid_ltss_locality_group": {
                    "2026-07": "GROUP_I",
                    "2026-08": "GROUP_I",
                },
                "medicaid_ltss_reported_gross_unearned_income": {"2026-08": 1_000.0},
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
        },
    }
    sim_br = Simulation(situation=sit_cf)
    ch_br = sim_br.get_branch("b8_r13_cf")
    del sim_br
    ch_br.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [1_000.0, -1.0]
    )
    assert list(
        ch_br.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [True, True]
    ch_br.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-07", branch_name="b8_r13_cf"
    )
    # Inherited July $4,000 must carry into August so applicant A fails!
    assert list(
        ch_br.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True]
    del ch_br

    sim_dr = Simulation(situation=sit_cf)
    assert list(
        sim_dr.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(bool)
    ) == [False, True]
    with tempfile.TemporaryDirectory() as td_dr:
        for pop in sim_dr.populations.values():
            for vn, hh in list(getattr(pop, "_holders", {}).items()):
                if getattr(hh.variable, "value_type", None) is str:
                    hh.delete_arrays()
        dump_simulation(sim_dr, td_dr)
        rest_dr = restore_simulation(td_dr, sim_dr.tax_benefit_system)
        rest_dr.get_holder(
            "medicaid_ltss_reported_gross_unearned_income"
        ).delete_arrays("2026-07")
        assert list(
            rest_dr.calculate("is_medicaid_ltss_income_eligible", "2026-08").astype(
                bool
            )
        ) == [True, True]
    del sim_dr

    # P1 #3: Sparse PA gross override reform must NOT suppress applicant B's savings interest.
    class _PaGrossWrapReform(Reform):
        def apply(self):
            orig_cls = self.variables["medicaid_ltss_gross_unearned_income"]
            orig_fn = orig_cls.get_formula("2026-07")

            class medicaid_ltss_gross_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return orig_fn(person, period, parameters)

            self.update_variable(medicaid_ltss_gross_unearned_income)

    sim_pa_sp = Simulation(
        reform=_PaGrossWrapReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_gross_unearned_income": {
                        f"2026-{m:02d}": 3_003.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        },
    )
    assert float(
        sim_pa_sp.calculate("medicaid_ltss_interest_income", PERIOD)[1]
    ) == pytest.approx(3.0)
    assert list(
        sim_pa_sp.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, True]
    del sim_pa_sp

    # P1 #4: Annual ssi_unearned_income precedence + separate interest_income must NOT double-subtract interest.
    sim_ssi_prec = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ssi_unearned_income": {YEAR: 36_036.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(
        sim_ssi_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_ssi_prec

    # R14 P1 #1: Child overrides synthesized Aug, deletes child Aug override, then updates
    # child July to $2,500 -> Aug & Sep MUST propagate to $2,500 (not stay stale $4,000).
    sim_ch_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-09": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-09": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-07": "NONE",
                        "2026-08": "NONE",
                        "2026-09": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                        "2026-09": 1,
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 1_000.0,
                        "2026-08": 1_000.0,
                        "2026-09": 1_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    ch_del = sim_ch_del.get_branch("child_del")
    del sim_ch_del
    ch_del.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    ch_del.delete_arrays("medicaid_ltss_reported_gross_unearned_income", "2026-08")
    ch_del.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [2_500.0, 1_000.0]
    )
    assert float(
        ch_del.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(2_500.0)
    assert float(
        ch_del.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-09")[0]
    ) == pytest.approx(2_500.0)
    del ch_del

    # R14 P1 #2a & #2b: Direct Jul-Dec medicaid_ltss_interest_income=0 blocks annual shortcut;
    # pension-only ssi_unearned_income reform does not subtract uncounted separate interest.
    sim_dir_zero_int = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_interest_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(
        sim_dir_zero_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_dir_zero_int

    class _PensionOnlySsiReform(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                def formula(person, period, parameters):
                    return person("taxable_pension_income", period)

            self.update_variable(ssi_unearned_income)

    sim_pen_only = Simulation(
        reform=_PensionOnlySsiReform,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_pension_income": {YEAR: 36_036.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pen_only.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pen_only

    # R14 P1 #4: Adding applicant B's explicit August 0 for countable excluded-resource interest
    # must NOT erase applicant A's carried $3/month countable interest in PA 6-month balance.
    sim_cnt_cf = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_003.0},
                    "medicaid_ltss_reported_interest_income": {PERIOD: 3.0},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        PERIOD: 3.0
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_556.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_interest_and_dividend_income": {
                        "2026-08": 0.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert not bool(sim_cnt_cf.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_cnt_cf

    # R14 P1 #6: VA va_medicaid_ltss_incurred_institutional_expenses preserves exact cents above $131,072.
    sim_va_inc_prec = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        PERIOD: 131_513.96
                    },
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        PERIOD: 131_072.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(
        sim_va_inc_prec.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_va_inc_prec

    # R15 P1 #1: Nested grandchild branch-local delete restores parent child-branch $4,500
    # (via parent_branch, not root $4,000), and holder-local annual delete restores
    # synth bit on Aug/Sep so a later July edit propagates.
    sim_nest = Simulation(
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
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 100.0,
                        "2026-09": 100.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    br_child = sim_nest.get_branch("b8_r15_child")
    br_child.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [4_500.0, 100.0]
    )
    br_grand = br_child.get_branch("b8_r15_grand")
    del br_child
    br_grand.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 100.0]
    )
    br_grand.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_grand.branch_name
    )
    assert float(
        br_grand.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_500.0)
    br_grand.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [2_500.0, -1.0]
    )
    # Child owned August ($4,500 explicit, not synth), so July edit must NOT overwrite Aug.
    assert float(
        br_grand.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_500.0)
    del br_grand
    # Annual holder-local delete on child restores root synth bit for Aug/Sep -> July edit propagates.
    br_ann = sim_nest.get_branch("b8_r15_ann_del")
    del sim_nest
    br_ann.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [4_500.0, 100.0]
    )
    br_ann.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        YEAR, branch_name=br_ann.branch_name
    )
    br_ann.set_input(
        "medicaid_ltss_reported_gross_unearned_income", PERIOD, [2_500.0, -1.0]
    )
    assert float(
        br_ann.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(2_500.0)
    assert float(
        br_ann.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-09")[0]
    ) == pytest.approx(2_500.0)
    del br_ann

    # R15 P1 #2a & #2b: Explicit adds reform retaining pension + interest keeps PA True,
    # while parameter-only reform removing interest from SSI sources returns PA False.
    class _AddsWithInterestReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["taxable_private_pension_income", "interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_pa_adds = Simulation(
        reform=_AddsWithInterestReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_pa_adds.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_pa_adds

    no_int_param_reform = Reform.from_dict(
        {
            "gov.ssa.ssi.income.sources.unearned": {
                "2026-01-01.2100-12-31": ["taxable_private_pension_income"]
            }
        },
        country_id="us",
    )
    sim_pa_noint = Simulation(
        reform=no_int_param_reform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_036.0},
                    "interest_income": {YEAR: 360.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    # Gross unearned is $3,003/mo (pension only, interest omitted from SSI list):
    # ($3,003 - $20 - $2,555) * 6 = $2,568 > $2,550 -> False.
    assert not bool(
        sim_pa_noint.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_noint

    # R15 P1 #3: Two-person PA simulation where B sets direct Jul-Dec interest=0
    # and A uses annual interest -> [True, False].
    sim_pa_2p = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "interest_income": {YEAR: 36.0},
                    "medicaid_ltss_interest_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "PA"}},
            },
        }
    )
    assert list(
        sim_pa_2p.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_pa_2p

    # R15 P1 #4: WY birth_year=2009 entrant with explicit July ssi=0 and annual
    # ssi_reported=180 from before admission remains UNMODELED / False per M901 § 14.
    sim_wy_ann_ssi = Simulation(
        situation={
            "people": {
                "m": {
                    "birth_year": {YEAR: 2009},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ssi": {PERIOD: 0.0},
                    "ssi_reported": {YEAR: 180.0},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "wy_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                }
            },
            "marital_units": {"m1": {"members": ["m"]}},
            "households": {"h1": {"members": ["m"], "state_code": {YEAR: "WY"}}},
        }
    )
    assert (
        sim_wy_ann_ssi.calculate(
            "medicaid_ltss_financial_pathway", PERIOD
        ).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        sim_wy_ann_ssi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_wy_ann_ssi

    # R15 P2 #2: Negative VA incurred institutional expense (-$131,072.02) floors to
    # $0.00 after applying signed precision residual -> exact $421.94 PASS.
    sim_va_neg = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_441.94},
                    "medicaid_ltss_cost_of_care": {PERIOD: 3_000.0},
                    "va_medicaid_ltss_incurred_institutional_expenses": {
                        PERIOD: -131_072.02
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_va_neg.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_va_neg

    # R16/R17 P1 #2: Deleting from default branch via child holder must NOT
    # overwrite child's explicit $5,000; sub-month delete 2026-08-15 must NOT alter
    # August's carry-forward marker; child delete of August override must rebuild
    # August input & precision residual from child July $4,000.02 (exact $421.94 VA pass);
    # grandchild deleting its parent's August override must restore parent synth marker
    # so editing July to $4,500.02 updates August and FAILS VA at $421.92.
    sim_cf = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_558.08},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    br_cf2 = sim_cf.get_branch("child_r16_keep_default")
    br_cf2.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    br_cf2.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_000.02, 0.0]
    )
    # While default still holds 2026-08, deleting child override rebuilds August
    # input & exact nonzero precision residual from child July $4,000.02.
    br_cf2.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_cf2.branch_name
    )
    aug_rebuilt = br_cf2.get_holder(
        "medicaid_ltss_reported_gross_unearned_income"
    ).get_array("2026-08", branch_name=br_cf2.branch_name)
    assert aug_rebuilt is not None and float(aug_rebuilt[0]) == pytest.approx(4_000.02)
    aug_res_rebuilt = br_cf2.get_holder(
        "medicaid_ltss_reported_gross_unearned_income_precision_residual"
    ).get_array("2026-08", branch_name=br_cf2.branch_name)
    exp_res_4000_02 = np.float32(
        np.float64(4_000.02) - np.float64(np.float32(4_000.02))
    )
    assert (
        aug_res_rebuilt is not None
        and np.float32(aug_res_rebuilt[0]) == exp_res_4000_02
    )
    assert bool(br_cf2.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_cf2

    br_cf = sim_cf.get_branch("child_r16")
    del sim_cf
    br_cf.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    # Deleting default branch via child holder must preserve child's explicit $5,000.
    br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name="default"
    )
    assert float(
        br_cf.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(5_000.0)
    # Sub-month delete 2026-08-15 must NOT clear explicit August protection on later July edit.
    br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08-15", branch_name=br_cf.branch_name
    )
    br_cf.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_000.02, 0.0]
    )
    assert float(
        br_cf.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(5_000.0)
    # When default already deleted 2026-08 too, deleting child's 2026-08 must NOT
    # manufacture a dense August array; normal carry-forward yields July $4,000.02.
    br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_cf.branch_name
    )
    assert (
        br_cf.get_holder("medicaid_ltss_reported_gross_unearned_income").get_array(
            "2026-08", branch_name=br_cf.branch_name
        )
        is None
    )
    assert float(
        br_cf.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_000.02)
    assert bool(br_cf.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_cf

    # Grandchild deleting parent's August override restores parent synth marker so editing July
    # to $4,500.02 updates August to $4,500.02 and FAILS VA ($921.94 > $421.94).
    sim_gc = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_558.08},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    br_p = sim_gc.get_branch("parent_r17")
    del sim_gc
    br_p.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    br_gc = br_p.get_branch("grandchild_r17")
    br_gc.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_p.branch_name
    )
    del br_p
    assert float(
        br_gc.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_000.0)
    br_gc.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_500.02, 0.0]
    )
    assert float(
        br_gc.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")[0]
    ) == pytest.approx(4_500.02)
    assert not bool(br_gc.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_gc

    # R16 P1 #4 & R17 P1 #3 & #4: PA declarative SSI unearned reforms (adds-only, subtracts
    # canceling interest, gov.abolitions.interest_income, and exact float64 annual reconstruction).
    class _PaTaxableIntOnlyReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "taxable_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_pa_tint = Simulation(
        reform=_PaTaxableIntOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pa_tint.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_tint

    # R17 P1 #4: Exact $2,550.00 six-month balance under declarative taxable-interest-only adds
    # ($36,000 pension + $0.02 taxable interest, $2,555 care) -> PASS in float64.
    sim_pa_exact_decl = Simulation(
        reform=_PaTaxableIntOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 0.02},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_pa_exact_decl.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_exact_decl

    # R17 P1 #3a: Canceling interest_income via subtracts on ssi_unearned_income must NOT double-deduct interest -> FAIL.
    # SSI's source list leaves interest out (20 CFR 416.1124(c)(22)), so the
    # reform lists it in adds for the subtraction to cancel.
    class _PaSubIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "interest_income"]
                subtracts = ["interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_pa_sub_int = Simulation(
        reform=_PaSubIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pa_sub_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_sub_int

    # R17 P1 #3b: Abolishing interest_income via gov.abolitions must NOT deduct $30/mo interest -> FAIL.
    class _PaAbolIntReform(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            ab_p = self.parameters.gov.abolitions
            if "interest_income" in ab_p.children:
                ab_p.interest_income.update(period="year:2026:10", value=True)
            else:
                ab_p.add_child(
                    "interest_income",
                    Parameter("interest_income", {"values": {"2026-01-01": True}}),
                )

    sim_pa_abol_int = Simulation(
        reform=_PaAbolIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_pa_abol_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_pa_abol_int

    # R18 P1 #4: Subtracting a component (tax_exempt_interest_income) of interest_income leaves only $12 excludable -> PA & VA FAIL.
    # The reform lists interest_income in adds, as SSI's source list leaves it out.
    class _SubTaxExemptIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "interest_income"]
                subtracts = ["tax_exempt_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_r18_sub_comp = Simulation(
        reform=_SubTaxExemptIntReform,
        situation={
            "people": {
                "pa_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "va_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "va_medicaid_ltss_locality_group": {PERIOD: "GROUP_I"},
                    "pension_income": {YEAR: 36_036.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_559.0},
                },
            },
            "marital_units": {"m1": {"members": ["pa_p"]}, "m2": {"members": ["va_p"]}},
            "households": {
                "h1": {"members": ["pa_p"], "state_code": {YEAR: "PA"}},
                "h2": {"members": ["va_p"], "state_code": {YEAR: "VA"}},
            },
        },
    )
    assert list(
        sim_r18_sub_comp.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(
            bool
        )
    ) == [False, False]
    del sim_r18_sub_comp

    # R18 P1 #5: Declarative adds=["pension_income", "interest_income"] with $200,000 + $0.01 interest keeps exact $2,550 PA boundary PASS.
    class _AddsAggIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_r18_agg_int = Simulation(
        reform=_AddsAggIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 200_000.0},
                    "tax_exempt_interest_income": {YEAR: 0.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r18_agg_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r18_agg_int

    # R18 P1 #6: Cross-entity declarative adds=["pension_income", "tax_unit_rental_income"] does not raise ValueError.
    class _CrossEntityAddsReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "tax_unit_rental_income"]

            self.update_variable(ssi_unearned_income)

    sim_r18_cross = Simulation(
        reform=_CrossEntityAddsReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "rental_income": {YEAR: 12.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r18_cross.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r18_cross

    # R18 P1 #7 & #8: Deep ancestor delete (default -> a -> b -> c) & root delete preserve carry-forward cleanly.
    sim_r18_del = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 4_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-08": 3_558.08},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-07": 1,
                        "2026-08": 1,
                    },
                    "va_medicaid_ltss_locality_group": {
                        "2026-07": "GROUP_I",
                        "2026-08": "GROUP_I",
                    },
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 5_000.0,
                        "2026-08": 1_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "VA"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "VA"}},
            },
        }
    )
    br_a = sim_r18_del.get_branch("r18_a")
    br_b = br_a.get_branch("r18_b")
    del br_a
    br_b.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-08", [5_000.0, 1_000.0]
    )
    br_c = br_b.get_branch("r18_c")
    br_c.get_holder("medicaid_ltss_reported_gross_unearned_income").delete_arrays(
        "2026-08", branch_name=br_b.branch_name
    )
    del br_b
    br_c.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_500.02, 0.0]
    )
    assert not bool(br_c.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del br_c

    # Root delete of August must NOT manufacture a dense [-1, -1] August input blocking carry-forward.
    sim_r18_del.delete_arrays("medicaid_ltss_reported_gross_unearned_income", "2026-08")
    assert list(
        sim_r18_del.calculate("medicaid_ltss_reported_gross_unearned_income", "2026-08")
    ) == pytest.approx([4_000.0, 5_000.0])
    sim_r18_del.delete_arrays("medicaid_ltss_reported_gross_unearned_income")
    sim_r18_del.set_input(
        "medicaid_ltss_reported_gross_unearned_income", "2026-07", [4_500.02, 0.0]
    )
    assert not bool(
        sim_r18_del.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )
    del sim_r18_del

    # R19 P1 #4: Signed component netting cancels matching add/subtract so interest_income
    # retains full $372 excludable interest ($2,550 <= $2,550 -> PASS).
    class _NetCancelTaxExemptIntReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = [
                    "pension_income",
                    "interest_income",
                    "tax_exempt_interest_income",
                ]
                subtracts = ["tax_exempt_interest_income"]

            self.update_variable(ssi_unearned_income)

    sim_r19_net = Simulation(
        reform=_NetCancelTaxExemptIntReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 12.0},
                    "tax_exempt_interest_income": {YEAR: 360.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r19_net.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r19_net

    # R19 P1 #5: Recursive float64 reconstruction of unmodified pension_income ->
    # taxable_pension_income -> public + private leaves preserves $0.01 above $300,000
    # ($2,550.005 > $2,550 -> FAIL).
    class _AddsPensionOnlyReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income"]

            self.update_variable(ssi_unearned_income)

    sim_r19_pen = Simulation(
        reform=_AddsPensionOnlyReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_public_pension_income": {YEAR: 300_000.0},
                    "taxable_private_pension_income": {YEAR: 0.01},
                    "medicaid_ltss_cost_of_care": {PERIOD: 24_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r19_pen.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r19_pen

    # R20 P2 #1: MedicaidLTSSSetting preserves legacy numeric indices (INSTITUTIONAL=0,
    # HCBS=1, UNKNOWN=2) with NONE appended at index 3.
    from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
        MedicaidLTSSSetting,
    )

    assert MedicaidLTSSSetting.INSTITUTIONAL.index == 0
    assert MedicaidLTSSSetting.HCBS.index == 1
    assert MedicaidLTSSSetting.UNKNOWN.index == 2
    assert MedicaidLTSSSetting.NONE.index == 3

    # R20 P2 #2 & R21 P2 #3: Cross-entity SSI reform (adds=["pension_income", "dividend_income"],
    # subtracts=["taxsim_dividends"]) cancels the $372 dividend when taxsim_dividends is computed
    # ($2,562 > $2,550 -> FAIL), while honoring explicit taxsim_dividends=0 so the $372 dividend
    # stays in gross SSI income and is excluded for spenddown ($2,520 <= $2,550 -> PASS).
    class _CrossEntDivCancelReform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class ssi_unearned_income(Variable):
                adds = ["pension_income", "dividend_income"]
                subtracts = ["taxsim_dividends"]

            self.update_variable(ssi_unearned_income)

    sim_r20_ce_div = Simulation(
        reform=_CrossEntDivCancelReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_024.0},
                    "qualified_dividend_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r20_ce_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r20_ce_div

    sim_r21_ce_exp_zero = Simulation(
        reform=_CrossEntDivCancelReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "qualified_dividend_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "tax_units": {
                "tu": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r21_ce_exp_zero.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r21_ce_exp_zero

    # R22 P1 #2: Inactive future (2027) setting formula must NOT treat Sep 2026
    # carried-forward acute setting as an explicit Oct 2026 non-acute readmission.
    class _Future2027SettingReformR22(Reform):
        def apply(self):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_setting import (
                MedicaidLTSSSetting,
            )

            class medicaid_ltss_setting(Variable):
                def formula_2027_01_01(person, period, parameters):
                    return np.full(person.count, MedicaidLTSSSetting.NONE)

            self.update_variable(medicaid_ltss_setting)

    sim_r22_pa = Simulation(
        reform=_Future2027SettingReformR22,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_setting": {
                        "2026-07": "INSTITUTIONAL",
                        "2026-08": "NONE",
                        "2026-09": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-09": True},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_cost_of_care": {"2026-07": 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r22_pa.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r22_pa

    # R22 P2 #3a: Abolishing subtractive taxsim_dividends keeps $372 dividends excluded -> PASS.
    sim_r22_abol = Simulation(
        reform=(
            _CrossEntDivCancelReform,
            Reform.from_dict(
                {"gov.abolitions.taxsim_dividends": {"2026-01-01.2026-12-31": True}},
                country_id="us",
            ),
        ),
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "qualified_dividend_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r22_abol.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r22_abol

    # R22 P2 #3b: Positive explicit taxsim_dividends added to SSI unearned retains dividend exclusion -> PASS.
    class _CrossEntDivAddReformR22(Reform):
        def apply(self):
            class ssi_unearned_income(Variable):
                adds = ["pension_income", "taxsim_dividends"]
                formula = None

            self.update_variable(ssi_unearned_income)

    sim_r22_add = Simulation(
        reform=_CrossEntDivAddReformR22,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "tax_units": {
                "tu": {"members": ["a"], "taxsim_dividends": {YEAR: 372.0}},
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r22_add.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r22_add

    # R23 P2 #1 + R24 P2 #3: Nested household -> tax_unit dividend alias with two tax units ($0 and $372)
    # uses replace_variable (never mutating shared baseline) so PA excludes the full $372 ($2,520 <= $2,550 -> True)
    # and subsequent unreformed simulations stay clean.
    class _NestedHhDivReformR23(Reform):
        def apply(self):
            from policyengine_us.entities import Household, Person
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class _hh_div_alias_r23(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Household dividend alias"
                adds = ["taxsim_dividends"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed SSI unearned income"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "_hh_div_alias_r23"]

            if "_hh_div_alias_r23" not in self.variables:
                self.add_variable(_hh_div_alias_r23)
            self.replace_variable(ssi_unearned_income)

    sim_r23_hh = Simulation(
        reform=_NestedHhDivReformR23,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                },
                "b": {"age": {YEAR: 50}},
            },
            "tax_units": {
                "tu1": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
                "tu2": {"members": ["b"], "taxsim_dividends": {YEAR: 372.0}},
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r23_hh.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r23_hh

    # Baseline simulation after _NestedHhDivReformR23 remains unmutated.
    sim_r24_base_chk = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "pension_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert float(
        sim_r24_base_chk.calculate("ssi_unearned_income", YEAR)[0]
    ) == pytest.approx(12_000.0)
    del sim_r24_base_chk

    # R24 P2 #1: 3-hop tax_unit -> household -> tax_unit dividend alias preserves
    # intermediate household projection ($186 per tax unit -> $15.50/mo excluded).
    class _ThreeHopTuHhTuDivReformR24(Reform):
        def apply(self):
            from policyengine_us.entities import Household, Person, TaxUnit
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class _hh_mid_div_r24(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Mid household dividend alias"
                adds = ["taxsim_dividends"]

            class _tu_outer_div_r24(Variable):
                value_type = float
                entity = TaxUnit
                definition_period = PE_YEAR
                label = "Outer tax-unit dividend alias"
                adds = ["_hh_mid_div_r24"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed SSI unearned income 3-hop"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "_tu_outer_div_r24"]

            if "_hh_mid_div_r24" not in self.variables:
                self.add_variable(_hh_mid_div_r24)
            if "_tu_outer_div_r24" not in self.variables:
                self.add_variable(_tu_outer_div_r24)
            self.replace_variable(ssi_unearned_income)

    sim_r24_3hop = Simulation(
        reform=_ThreeHopTuHhTuDivReformR24,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    # Gross $3,000 + $15.50 ($186/12) - $15.50 excl - $20 - $2,555 = $425/mo ($2,550/6mo) -> True
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    # $2,554.99 -> $2,550.06 > $2,550 -> False
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                },
            },
            "tax_units": {
                "tu1": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
                "tu2": {"members": ["b"], "taxsim_dividends": {YEAR: 372.0}},
            },
            "marital_units": {
                "m1": {"members": ["a"]},
                "m2": {"members": ["b"]},
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert list(
        sim_r24_3hop.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r24_3hop

    # R24 P2 #2: Explicitly supplied combined interest-and-dividend household alias ($372)
    # is recognized as excludable under 20 C.F.R. § 416.1124(c)(22) ($2,520 <= $2,550 -> True).
    class _CombinedIntDivAliasReformR24(Reform):
        def apply(self):
            from policyengine_us.entities import Household, Person
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class _hh_int_div_r24(Variable):
                value_type = float
                entity = Household
                definition_period = PE_YEAR
                label = "Combined interest and dividend alias"
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "Reformed SSI unearned combined alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "_hh_int_div_r24"]

            if "_hh_int_div_r24" not in self.variables:
                self.add_variable(_hh_int_div_r24)
            self.replace_variable(ssi_unearned_income)

    sim_r24_comb = Simulation(
        reform=_CombinedIntDivAliasReformR24,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "_hh_int_div_r24": {YEAR: 372.0},
                }
            },
        },
    )
    assert bool(sim_r24_comb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r24_comb

    # R25 P2 #1: PA 3-hop tax_unit ($372.01) -> household -> tax_unit -> person keeps exact float64 cancellation ($2,550.00 exact pass).
    sim_r25_3hop = Simulation(
        reform=_ThreeHopTuHhTuDivReformR24,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_555.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                },
            },
            "tax_units": {
                "tu1": {"members": ["a"], "taxsim_dividends": {YEAR: 0.0}},
                "tu2": {"members": ["b"], "taxsim_dividends": {YEAR: 372.01}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert list(
        sim_r25_3hop.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, False]
    del sim_r25_3hop

    # R25 P2 #2: PA combined alias ($372) minus subtracted dividends ($240) leaves only $132 excludable -> fails at $2,554.99 care cost.
    class _CombAliasMinusDivReformR25(Reform):
        def apply(self):
            from policyengine_us.model_api import USD, YEAR as PE_YEAR, Household

            class r25_hh_int_div_sub(Variable):
                value_type = float
                entity = Household
                label = "Household combined int+div alias for subtraction test"
                unit = USD
                definition_period = PE_YEAR
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned income with combined alias minus dividends"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r25_hh_int_div_sub"]
                subtracts = ["dividend_income"]

            if "r25_hh_int_div_sub" not in self.variables:
                self.add_variable(r25_hh_int_div_sub)
            self.replace_variable(ssi_unearned_income)

    sim_r25_sub = Simulation(
        reform=_CombAliasMinusDivReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r25_hh_int_div_sub": {YEAR: 372.0},
                }
            },
        },
    )
    assert not bool(
        sim_r25_sub.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r25_sub

    # R25 P2 #3: Directly supplied Person-level combined int+div alias ($372) is excluded -> passes.
    class _PersonCombAliasReformR25(Reform):
        def apply(self):
            from policyengine_us.model_api import USD, YEAR as PE_YEAR

            class r25_person_int_div(Variable):
                value_type = float
                entity = Person
                label = "Person combined int+div alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["interest_income", "dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned income with person combined alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r25_person_int_div"]

            if "r25_person_int_div" not in self.variables:
                self.add_variable(r25_person_int_div)
            self.replace_variable(ssi_unearned_income)

    sim_r25_pcomb = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r25_pcomb.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r25_pcomb

    # R25 P2 #4: Reforming federal SSI student age limit to 19 must NOT disable VA's calendar under-19 SPA VA-24-0004 § C disregard for a July 2 birthday student.
    class _FedStuAgeLimit19R25(Reform):
        def apply(self):
            def _mod(parameters):
                parameters.gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student.age_limit.update(
                    period="year:2026:1", value=19
                )
                return parameters

            self.modify_parameters(_mod)

    sim_r25_va_fed19 = Simulation(
        reform=_FedStuAgeLimit19R25,
        situation={
            "people": {
                "jul2_pass": {
                    "birth_year": {YEAR: 2007},
                    "social_security_birth_month": {YEAR: 7},
                    "social_security_birth_day": {YEAR: 2},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_full_time_student": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 5_000.0},
                }
            },
            "marital_units": {"m": {"members": ["jul2_pass"]}},
            "households": {"h": {"members": ["jul2_pass"], "state_code": {YEAR: "VA"}}},
        },
    )
    assert bool(
        sim_r25_va_fed19.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r25_va_fed19

    # R26 P2 #1: Annual reconstruction in _decl_src_val64 honors explicit monthly
    # inputs on a declarative household alias ($372 entered for July -> $36,372
    # annual SSI unearned income -> at $2,560 care, 6-mo balance is $2,706 > $2,550 -> False).
    class _HhMonthlyAlimonyAliasR26(Reform):
        def apply(self):
            from policyengine_us.model_api import (
                Household,
                MONTH,
                Person,
                USD,
                Variable,
                YEAR as PE_YEAR,
            )

            class r26_hh_alimony(Variable):
                value_type = float
                entity = Household
                label = "HH alimony alias"
                unit = USD
                definition_period = MONTH
                adds = ["alimony_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned with HH monthly alimony alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r26_hh_alimony"]

            if "r26_hh_alimony" not in self.variables:
                self.add_variable(r26_hh_alimony)
            self.replace_variable(ssi_unearned_income)

    sim_r26_mo_hh = Simulation(
        reform=_HhMonthlyAlimonyAliasR26,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r26_hh_alimony": {PERIOD: 372.0},
                }
            },
        },
    )
    assert not bool(
        sim_r26_mo_hh.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r26_mo_hh

    # R26 P2 #2: Computed Person alias adding $372 interest and subtracting $240
    # dividends contributes $132 net to gross; exclusion must be $132 (not $372),
    # so at $2,554.99 care 6-mo balance is $2,550.06 > $2,550 -> False.
    class _PersonIntMinusDivComputedR26(Reform):
        def apply(self):
            from policyengine_us.model_api import (
                Person,
                USD,
                Variable,
                YEAR as PE_YEAR,
            )

            class r26_int_minus_div(Variable):
                value_type = float
                entity = Person
                label = "Person interest minus dividend alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["interest_income"]
                subtracts = ["dividend_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned with int minus div alias"
                unit = USD
                definition_period = PE_YEAR
                adds = ["pension_income", "r26_int_minus_div"]

            if "r26_int_minus_div" not in self.variables:
                self.add_variable(r26_int_minus_div)
            self.replace_variable(ssi_unearned_income)

    sim_r26_comp_sub = Simulation(
        reform=_PersonIntMinusDivComputedR26,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "qualified_dividend_income": {YEAR: 240.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_554.99},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r26_comp_sub.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r26_comp_sub

    # R26 P2 #3: Directly supplied $372 annual combined alias with $0 monthly
    # dividend report still excludes the $31/mo interest from the combined alias
    # -> at $2,560 care, 6-mo balance is $2,520 <= $2,550 -> True.
    sim_r26_zero_div = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_dividend_income": {PERIOD: 0.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(
        sim_r26_zero_div.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r26_zero_div

    # R27 P2 #1: Directly supplied monthly household interest alias ($372 in July)
    # is collected by _collect_ce_int_div and excluded -> $2,520 <= $2,550 -> True.
    class _HhMonthlyIntAliasR27(Reform):
        def apply(self):
            from policyengine_us.model_api import Household, MONTH, USD, Variable, YEAR

            class r27_hh_monthly_int_alias(Variable):
                value_type = float
                entity = Household
                label = "R27 household monthly interest alias"
                definition_period = MONTH
                unit = USD
                adds = ["interest_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                label = "SSI unearned income"
                definition_period = YEAR
                unit = USD
                adds = [
                    "taxable_private_pension_income",
                    "r27_hh_monthly_int_alias",
                ]

            if "r27_hh_monthly_int_alias" not in self.variables:
                self.add_variable(r27_hh_monthly_int_alias)
            else:
                self.replace_variable(r27_hh_monthly_int_alias)
            self.replace_variable(ssi_unearned_income)

    sim_r27_hh_int = Simulation(
        reform=_HhMonthlyIntAliasR27,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r27_hh_monthly_int_alias": {PERIOD: 372.0},
                }
            },
        },
    )
    assert bool(sim_r27_hh_int.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r27_hh_int

    # R27 P2 #2: Directly supplied $372 annual combined alias ($31/mo) with $10/mo
    # reported dividends in all 6 months must NOT double-deduct ($31 once, not $41)
    # -> at $2,550 monthly care, 6-mo balance is $2,580 > $2,550 -> False.
    sim_r27_no_double = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_dividend_income": {
                        f"2026-{m:02d}": 10.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(
        sim_r27_no_double.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0]
    )
    del sim_r27_no_double

    # R28 P2 #1: July $0 override on a monthly household alias adding interest +
    # alimony preserves the remaining 11 months ($341) of traceable interest ->
    # at $2,560 monthly care, balance is $2,520 <= $2,550 -> eligible.
    from policyengine_us.model_api import YEAR as YEAR_P, Household, USD

    class _HhMonthlyMixedAliasR28(Reform):
        def apply(self):
            class r28_hh_monthly_mixed_alias(Variable):
                value_type = float
                entity = Household
                definition_period = MONTH
                unit = USD
                label = "Monthly household interest+alimony alias R28"
                adds = ["interest_income", "alimony_income"]

            class ssi_unearned_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_P
                unit = USD
                label = "SSI unearned income with monthly household mixed alias R28"
                adds = [
                    "taxable_private_pension_income",
                    "r28_hh_monthly_mixed_alias",
                ]

            if "r28_hh_monthly_mixed_alias" not in self.variables:
                self.add_variable(r28_hh_monthly_mixed_alias)
            else:
                self.replace_variable(r28_hh_monthly_mixed_alias)
            self.replace_variable(ssi_unearned_income)

    sim_r28_1 = Simulation(
        reform=_HhMonthlyMixedAliasR28,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "taxable_interest_income": {YEAR: 372.0},
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {
                "h": {
                    "members": ["a"],
                    "state_code": {YEAR: "PA"},
                    "r28_hh_monthly_mixed_alias": {PERIOD: 0.0},
                }
            },
        },
    )
    assert bool(sim_r28_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_1

    # R28 P2 #2: $372 annual combined alias ($31/mo) with $41/mo reported dividend
    # must NOT exclude more than the $31/mo actually in gross -> at $2,550 care,
    # balance is $2,580 > $2,550 -> False.
    sim_r28_2 = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_dividend_income": {
                        f"2026-{m:02d}": 41.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_550.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert not bool(sim_r28_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_2

    # R28 P2 #3: $372 annual combined alias ($31/mo) with BOTH monthly interest &
    # dividend reports = $0 still preserves the $31/mo exclusion -> at $2,560 care,
    # balance is $2,520 <= $2,550 -> True.
    sim_r28_3 = Simulation(
        reform=_PersonCombAliasReformR25,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "taxable_private_pension_income": {YEAR: 36_000.0},
                    "r25_person_int_div": {YEAR: 372.0},
                    "medicaid_ltss_reported_interest_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_reported_dividend_income": {
                        f"2026-{m:02d}": 0.0 for m in range(7, 13)
                    },
                    "medicaid_ltss_cost_of_care": {PERIOD: 2_560.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        },
    )
    assert bool(sim_r28_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_3

    # R28 P2 #4: VA disabled 18-year-old reporting attendance solely via monthly
    # medicaid_ltss_is_ssi_regularly_attending_student gets full under-19 student
    # earned-income disregard ($4,000 July wages -> $0 countable <= $421.94 -> True).
    sim_r28_4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 18},
                    "meets_ssi_disability_criteria": {YEAR: True},
                    "is_full_time_student": {YEAR: False},
                    "medicaid_ltss_is_ssi_regularly_attending_student": {PERIOD: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_earned_income": {PERIOD: 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "VA"}}},
        }
    )
    assert bool(sim_r28_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_r28_4

    # R28 P2 #5: PA Jan $4,000 NF cost, May discharge, June acute-only hospital stay
    # must NOT revive $24,000 NF projection in a new July budget without explicit
    # non-acute INSTITUTIONAL readmission -> balance $17,880 > $2,550 -> False.
    sim_r28_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-05": "NONE",
                        "2026-06": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_is_hospital_inpatient": {"2026-06": True},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_000.0
                    },
                    "medicaid_ltss_cost_of_care": {"2026-01": 4_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "PA"}}},
        }
    )
    assert not bool(sim_r28_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
