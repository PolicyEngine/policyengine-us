"""Regression checks for the opt-in Medicaid LTSS financial-threshold screen:
batch 6 long-term care insurance axis and review rounds 32-72.

Moved verbatim from test_medicaid_ltss_financial_invariants.py, which had grown
to over an hour in one file, longer than a CI shard can safely run.
"""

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


def _batch6_sim(situation=None, reform=None, **kwargs):
    """Build a Simulation for Batch 6 tests using PolicyEngine US's native
    isolated reform machinery (no custom test-only parameter proxy)."""
    return Simulation(situation=situation, reform=reform, **kwargs)


def test_batch6_ltci_axis_regressions():
    """Verify Batch 6 Round-32/33 LTCI axis preprocessing (fully covered sole/dual annual axes,
    1D and independent 2D annual+monthly axes in both dimension orders, scalar monthly input with
    default_input_period, and multi-year year:2026:2 applicant isolation)."""
    YEAR = "2026"
    PERIOD = "2026-07"

    # R32 P1 #1: Fully covered annual axis (12 parallel monthly axes on A + static $12k annual on B).
    sim_full_cov = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    },
                    *[
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 1_000.0,
                            "max": 1_000.0,
                            "period": f"2026-{m:02d}",
                            "index": 0,
                        }
                        for m in range(1, 13)
                    ],
                ]
            ],
        }
    )
    assert list(
        sim_full_cov.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0])

    # R32 P1 #2: Static $12,000 annual LTCI on B + July axis [$800, $1,000] preserves $12,000 total
    # on BOTH sweep endpoints (point 0: Aug=$1,018.18 -> AR pass; point 1: Aug=$1,000 -> AR fail).
    sim_stat_mo = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 4_000.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 1,
                    }
                ]
            ],
        }
    )
    b_yr = sim_stat_mo.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    assert float(b_yr[1]) == pytest.approx(12_000.0, abs=0.05)
    assert float(b_yr[3]) == pytest.approx(12_000.0, abs=0.05)
    b_aug = sim_stat_mo.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-08"
    )
    assert float(b_aug[1]) == pytest.approx((12_000.0 - 800.0) / 11.0, abs=0.05)
    assert float(b_aug[3]) == pytest.approx(1_000.0, abs=0.05)
    b_elig = sim_stat_mo.calculate(
        "is_medicaid_ltss_income_eligible", "2026-08"
    ).astype(bool)
    assert bool(b_elig[1]) and (not bool(b_elig[3]))

    # R32 P1 #3: Scalar $800 LTCI input with default_input_period="2026-07" + annual axis [$12k, $24k].
    sim_scalar_mo = Simulation(
        default_input_period=PERIOD,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": "INSTITUTIONAL",
                    "medicaid_ltss_waiver": "NONE",
                    "medicaid_ltss_non_delaware_assistance_unit_size": 1,
                    "medicaid_ltss_reported_gross_unearned_income": 3_900.0,
                    "medicaid_ltss_long_term_care_insurance_income": 800.0,
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_scalar_mo.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([800.0, 800.0])
    assert not any(
        sim_scalar_mo.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )

    # R33 P1 #1a: Static $12,000 annual + independent 2D July [$800, $1,000] x Aug [$1,000, $1,200].
    sim_2d_mo = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_200.0,
                        "period": "2026-08",
                        "index": 0,
                    }
                ],
            ],
        }
    )
    assert list(
        sim_2d_mo.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0], abs=0.05)
    jun_2d = sim_2d_mo.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-06"
    )
    assert float(jun_2d[0]) == pytest.approx(1_020.0, abs=0.05)
    assert bool(sim_2d_mo.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])

    # R33 P1 #1b: Independent Annual x July axes match regardless of dimension order.
    ax_ann = {
        "name": "medicaid_ltss_long_term_care_insurance_income",
        "count": 2,
        "min": 12_000.0,
        "max": 24_000.0,
        "period": YEAR,
        "index": 0,
    }
    ax_jul = {
        "name": "medicaid_ltss_long_term_care_insurance_income",
        "count": 2,
        "min": 800.0,
        "max": 1_000.0,
        "period": "2026-07",
        "index": 0,
    }
    res_orders = []
    for axes_ord in ([[ax_ann], [ax_jul]], [[ax_jul], [ax_ann]]):
        s_ord = Simulation(
            situation={
                "people": {"a": {"age": {YEAR: 75}}},
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": axes_ord,
            }
        )
        res_orders.append(
            sorted(
                zip(
                    np.round(
                        s_ord.calculate(
                            "medicaid_ltss_long_term_care_insurance_income", YEAR
                        ),
                        2,
                    ).tolist(),
                    np.round(
                        s_ord.calculate(
                            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
                        ),
                        2,
                    ).tolist(),
                    np.round(
                        s_ord.calculate(
                            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
                        ),
                        2,
                    ).tolist(),
                )
            )
        )
    assert res_orders[0] == res_orders[1]

    # R33 P1 #2a & #2b: Fully covered sole annual axis and two fully covered annual axes in one dimension.
    sim_sole_cov = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        f"2026-{m:02d}": 1_000.0 for m in range(1, 13)
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_sole_cov.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0])

    sim_dual_cov = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        f"2026-{m:02d}": 1_000.0 for m in range(1, 13)
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        f"2026-{m:02d}": 1_000.0 for m in range(1, 13)
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 1,
                    },
                ]
            ],
        }
    )
    assert list(
        sim_dual_cov.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([12_000.0, 12_000.0, 12_000.0, 12_000.0])

    # R33 P1 #3: Multi-year LTCI input ("year:2026:2": 24_000) on B stays isolated ($1,000/mo -> PASS)
    # when A adds a July axis.
    sim_my_iso = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_980.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    b_jul_ltci = sim_my_iso.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert float(b_jul_ltci[1]) == pytest.approx(1_000.0, abs=0.05)
    assert float(b_jul_ltci[3]) == pytest.approx(1_000.0, abs=0.05)
    b_jul_elig = sim_my_iso.calculate(
        "is_medicaid_ltss_income_eligible", PERIOD
    ).astype(bool)
    assert bool(b_jul_elig[1]) and bool(b_jul_elig[3])

    # R34 P1 #1: Second applicant B with $500 June LTCI in A's July x August 2D sweep
    # must NOT leave A's June explicit marker False (A's $1,020 June LTCI excludes -> pass).
    sim_r34_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_200.0,
                        "period": "2026-08",
                        "index": 0,
                    }
                ],
            ],
        }
    )
    a_jun_ltci = sim_r34_1.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-06"
    )[0::2]
    a_jun_elig = sim_r34_1.calculate(
        "is_medicaid_ltss_income_eligible", "2026-06"
    ).astype(bool)[0::2]
    assert list(a_jun_ltci) == pytest.approx(
        [1_020.0, 1_000.0, 1_000.0, 980.0], abs=0.05
    )
    assert list(a_jun_elig) == [True, False, False, False]

    # R34 P1 #2: Dropping A's fully covered 1-point annual dimension before B's July & annual
    # dimensions must remap B's dimension index without IndexError.
    all_12_a = {f"2026-{m:02d}": 1_000.0 for m in range(1, 13)}
    sim_r34_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": all_12_a,
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 4_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 1,
                        "min": 12_000.0,
                        "max": 12_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 13_100.0,
                        "period": YEAR,
                        "index": 1,
                    }
                ],
            ],
        }
    )
    b_jun_r2 = sim_r34_2.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-06"
    )[1::2]
    assert len(b_jun_r2) == 4
    assert sorted(round(float(x), 2) for x in b_jun_r2) == pytest.approx(
        [1_000.0, 1_018.18, 1_100.0, 1_118.18], abs=0.05
    )

    # R34 P1 #3: 12 monthly axes in dim 0 + consistent annual axis in dim 0 + 2nd dim
    # must NOT overwrite January's genuine $800-$1,000 sweep (and inconsistent annual
    # totals are rejected just like plain Core).
    dim0_12 = [
        {
            "name": "medicaid_ltss_long_term_care_insurance_income",
            "count": 2,
            "min": 800.0 if m == 1 else 1_000.0,
            "max": 1_000.0,
            "period": f"2026-{m:02d}",
            "index": 0,
        }
        for m in range(1, 13)
    ] + [
        {
            "name": "medicaid_ltss_long_term_care_insurance_income",
            "count": 2,
            "min": 11_800.0,
            "max": 12_000.0,
            "period": YEAR,
            "index": 0,
        }
    ]
    sim_r34_3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 3_980.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                dim0_12,
                [
                    {
                        "name": "age",
                        "count": 2,
                        "min": 75,
                        "max": 76,
                        "period": YEAR,
                        "index": 0,
                    }
                ],
            ],
        }
    )
    jan_ltci_r3 = sim_r34_3.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-01"
    )
    jan_elig_r3 = sim_r34_3.calculate(
        "is_medicaid_ltss_income_eligible", "2026-01"
    ).astype(bool)
    assert sorted(round(float(x), 2) for x in jan_ltci_r3) == pytest.approx(
        [800.0, 800.0, 1_000.0, 1_000.0], abs=0.05
    )
    assert sum(bool(x) for x in jan_elig_r3) == 2

    # R34 P1 #4: Multi-year "year:2026:2": 24,000 + explicit "2026": 18,000 leaves
    # exact $6,000 ($500/mo) in 2027 even when another person adds a 2026 monthly axis.
    sim_r34_4 = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0,
                        "2026": 18_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": PERIOD,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    b_2027_jan = sim_r34_4.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2027-01"
    )[1::2]
    assert list(b_2027_jan) == pytest.approx([500.0, 500.0], abs=0.05)

    # R34 P1 #5: Rejected simulation after LTCI preprocessing must NOT contaminate
    # the next valid simulation in the same context.
    with pytest.raises(Exception):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": {
                            YEAR: 12_000.0
                        },
                    }
                },
                "households": {
                    "h": {"members": ["missing_person"], "state_code": {YEAR: "AR"}}
                },
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 800.0,
                            "max": 1_000.0,
                            "period": "2026-07",
                            "index": 0,
                        }
                    ],
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 1_000.0,
                            "max": 1_200.0,
                            "period": "2026-08",
                            "index": 0,
                        }
                    ],
                ],
            }
        )
    sim_r34_5 = Simulation(
        situation={
            "people": {"a": {}},
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "age",
                        "count": 2,
                        "min": 65,
                        "max": 75,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r34_5.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([0.0, 0.0], abs=1e-6)

    # R35 P1 #1 & R36 P2 #1: Rejected US multidim LTCI build (missing_person ->
    # SituationParsingError) clears _PENDING_LTCI_MULTIDIM and must NOT break a
    # subsequent plain Core age sweep.
    from policyengine_core.entities import Entity as _CoreEntity
    from policyengine_core.errors import SituationParsingError
    from policyengine_core.periods import YEAR as _CORE_YEAR
    from policyengine_core.simulations import Simulation as _CoreSimulation
    from policyengine_core.taxbenefitsystems import TaxBenefitSystem as _CoreTBS
    from policyengine_core.variables import Variable as _CoreVariable
    from policyengine_us.system import _PENDING_LTCI_MULTIDIM

    _CorePerson = _CoreEntity("person", "people", "Person", "")

    class age(_CoreVariable):
        value_type = int
        entity = _CorePerson
        definition_period = _CORE_YEAR
        label = "Age"

    class _PlainCoreTBS(_CoreTBS):
        def __init__(self):
            super().__init__([_CorePerson])
            if self.get_variable(age.__name__) is None:
                self.add_variable(age)
            else:
                self.update_variable(age)

    with pytest.raises(SituationParsingError):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": {
                            YEAR: 12_000.0
                        },
                    }
                },
                "households": {
                    "h": {"members": ["missing_person"], "state_code": {YEAR: "AR"}}
                },
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 800.0,
                            "max": 1_000.0,
                            "period": "2026-07",
                            "index": 0,
                        }
                    ],
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 1_000.0,
                            "max": 1_200.0,
                            "period": "2026-08",
                            "index": 0,
                        }
                    ],
                ],
            }
        )
    assert _PENDING_LTCI_MULTIDIM.get() is None
    plain_sim = _CoreSimulation(
        tax_benefit_system=_PlainCoreTBS(),
        situation={
            "people": {"a": {}},
            "axes": [
                [{"name": "age", "count": 2, "min": 65, "max": 75, "period": YEAR}]
            ],
        },
    )
    assert list(plain_sim.calculate("age", YEAR)) == [65, 75]

    # R35 P1 #2a: Overlapping multi-year totals (year:2026:3=$36,000 + year:2027:2=$18,000)
    # with unrelated B July sweep yield $1,500/mo in 2026 and $750/mo in 2027-28.
    sim_r35_2a = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:3": 36_000.0,
                        "year:2027:2": 18_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r35_2a.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0::2]
    ) == pytest.approx([1_500.0, 1_500.0], abs=0.05)
    assert list(
        sim_r35_2a.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-01"
        )[0::2]
    ) == pytest.approx([750.0, 750.0], abs=0.05)

    # R35 P1 #2b: Partial calendar-year overlap (year:2026-07:2=$24,000 + 2026=$18,000)
    # with unrelated B July sweep gives $1,500 in July 2026 and $833.33 in Jan 2027.
    sim_r35_2b = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_200.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026-07:2": 24_000.0,
                        "2026": 18_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r35_2b.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0::2]
    ) == pytest.approx([1_500.0, 1_500.0], abs=0.05)
    assert list(
        sim_r35_2b.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-01"
        )[0::2]
    ) == pytest.approx([833.3333, 833.3333], abs=0.05)
    assert list(
        sim_r35_2b.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0::2].astype(
            bool
        )
    ) == [True, True]

    # R35 P1 #3a & #3b: Multi-year remainder reflects A's own July sweep ($1,008.70 / $991.30
    # in BOTH June 2026 & June 2027) AND A's annual 2026 sweep ($1,000 / $500 in Jan 2027).
    sim_r35_3a = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_200.0,
                        "period": "2026-07",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r35_3a.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([23_200.0 / 23.0, 22_800.0 / 23.0], abs=0.05)
    assert list(
        sim_r35_3a.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-06")
    ) == pytest.approx([23_200.0 / 23.0, 22_800.0 / 23.0], abs=0.05)

    sim_r35_3b = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0,
                        "2026": 18_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 18_000.0,
                        "period": "2026",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ],
            ],
        }
    )
    assert sorted(
        list(
            sim_r35_3b.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2027-01"
            )[0::2]
        )
    ) == pytest.approx([500.0, 500.0, 1_000.0, 1_000.0], abs=0.05)

    # R35 P1 #4: A's two-year LTCI sweep ($24,000-$26,400) with B's July sweep yields
    # $1,000/$1,100 for A in July (passing at $3,980 gross) and $0 (never negative) for B in June.
    sim_r35_4 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_980.0},
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 24_000.0,
                        "max": 26_400.0,
                        "period": "year:2026:2",
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 800.0,
                        "max": 1_000.0,
                        "period": "2026-07",
                        "index": 1,
                    }
                ],
            ],
        }
    )
    assert sorted(
        list(
            sim_r35_4.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2026-07"
            )[0::2]
        )
    ) == pytest.approx([1_000.0, 1_000.0, 1_100.0, 1_100.0], abs=0.05)
    assert list(
        sim_r35_4.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            1::2
        ]
    ) == pytest.approx([0.0, 0.0, 0.0, 0.0], abs=1e-6)
    assert list(
        sim_r35_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0::2].astype(
            bool
        )
    ) == [True, True, True, True]

    # R35 P1 #5: Fiscal-year LTCI (year:2026-07=$12,000) keeps July explicit marker True
    # even when B supplies a June LTCI receipt outside A's period.
    sim_r35_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_980.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026-07": 12_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert bool(
        sim_r35_5.calculate("medicaid_ltss_ltci_explicit_input_marker", PERIOD)[0]
    )
    assert bool(sim_r35_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R36 P1 #1: Overlapping annual & multi-year inputs without 1-month inputs
    # must NOT zero or negate another applicant's LTCI.
    sim_r36_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_950.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026:2": 24_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        sim_r36_1.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 1_000.0], abs=1e-4)
    sim_r36_1_a_iso = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        }
    )
    a_2027_iso = float(
        sim_r36_1_a_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2027-07"
        )[0]
    )
    assert list(
        sim_r36_1.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-07")
    ) == pytest.approx([a_2027_iso, 1_000.0], abs=1e-2)
    assert bool(
        sim_r36_1.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[1]
    )

    # R36 P1 #2: Equal-length overlapping periods preserve Core insertion order.
    sim_r36_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 100.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "year:2026-07": 12_000.0,
                        "2026": 18_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_r36_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(1_000.0, abs=1e-4)
    assert not bool(sim_r36_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R36 P1 #3: Exact remainder arithmetic agrees alone and with unrelated A.
    for with_a in (False, True):
        ppl_r36_3 = {
            "b": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_982.0},
                "medicaid_ltss_long_term_care_insurance_income": {
                    "2025": 12_000.02,
                    "year:2025:2": 24_000.02,
                },
            }
        }
        mus_r36_3 = {"m2": {"members": ["b"]}}
        hhs_r36_3 = {"h2": {"members": ["b"], "state_code": {YEAR: "AR"}}}
        if with_a:
            ppl_r36_3["a"] = {
                "age": {YEAR: 75},
                "medicaid_ltss_long_term_care_insurance_income": {"2025-06": 100.0},
            }
            mus_r36_3["m1"] = {"members": ["a"]}
            hhs_r36_3["h1"] = {"members": ["a"], "state_code": {YEAR: "AR"}}
        sim_r36_3 = Simulation(
            situation={
                "people": ppl_r36_3,
                "marital_units": mus_r36_3,
                "households": hhs_r36_3,
            }
        )
        assert float(
            sim_r36_3.calculate(
                "medicaid_ltss_long_term_care_insurance_income", PERIOD
            )[0]
        ) == pytest.approx(1_000.0, abs=1e-6)
        assert bool(sim_r36_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R36 P1 #4 & #5: Core numeric expressions ("100 + 100") and equivalent period
    # keys ({"2026": 24000, "year:2026:1": 12000}) parse cleanly without crash.
    sim_r36_45 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": "100 + 100"
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026": 24_000.0,
                        "year:2026:1": 12_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        sim_r36_45.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([200.0, 1_000.0], abs=1e-4)

    # R36 P1 #6: Formula-free (set_input=None) annual LTCI axis retains uncovered June.
    class _NoSetInputLtciReform(Reform):
        def apply(self):
            self.variables[
                "medicaid_ltss_long_term_care_insurance_income"
            ].set_input = None

    sim_r36_6 = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "period": YEAR,
                        "index": 1,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r36_6.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            1::2
        ]
    ) == pytest.approx([1_000.0, 1_500.0], abs=1e-4)
    assert list(
        sim_r36_6.calculate("is_medicaid_ltss_income_eligible", "2026-06")[1::2]
    ) == [True, True]

    # R36 P1 #7: AR annual LTCI input preserves CO July->August LTCI carry-forward.
    sim_r36_7 = Simulation(
        situation={
            "people": {
                "ar_p": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_p": {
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
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["ar_p"]},
                "m2": {"members": ["co_p"]},
            },
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r36_7.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            1
        ]
    ) == pytest.approx(1_000.0, abs=1e-4)
    assert float(
        sim_r36_7.calculate("medicaid_ltss_countable_income", "2026-08")[1]
    ) == pytest.approx(2_500.0, abs=1e-4)
    assert bool(sim_r36_7.calculate("is_medicaid_ltss_income_eligible", "2026-08")[1])

    # R37 P1 #7: Updating CO July LTCI via set_input ($1,000 -> $2,000) updates synthetic August carry.
    sim_r36_7.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [1_000.0, 2_000.0]
    )
    assert float(
        sim_r36_7.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            1
        ]
    ) == pytest.approx(2_000.0, abs=1e-4)

    # R37 P1 #2: Axis override preserves replaced static entry's insertion position
    # ({"2026": 200, "year:2026-07": 18000} + 2026 axis $12k-$24k -> July [1000, 2000]).
    sim_r37_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026": 200.0,
                        "year:2026-07": 18_000.0,
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "2026",
                        "index": 0,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r37_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-07")
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    # R37 P1 #3a: Equivalent static periods {"2026": 24000, "month:2026-01:12": 12000} -> July $1,000.
    sim_r37_3a = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026": 24_000.0,
                        "month:2026-01:12": 12_000.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_r37_3a.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0]
    ) == pytest.approx(1_000.0, abs=1e-4)

    # R37 P1 #3b & #4: Under set_input=None, year:2026:1 builds cleanly without KeyError,
    # and overlapping Feb-start ($5k-$6k) vs Jan-start ($1k-$1.5k) picks Feb-start in July.
    sim_r37_3b = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "year:2026:1",
                        "index": 0,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "count": 2,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r37_3b.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-07"
        )[0::2]
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    sim_r37_4 = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "year:2026-02",
                        "index": 0,
                        "min": 5_000.0,
                        "max": 6_000.0,
                        "count": 2,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "period": "2026",
                        "index": 0,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "count": 2,
                    },
                ]
            ],
        },
    )
    assert list(
        sim_r37_4.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-07")[
            0::2
        ]
    ) == pytest.approx([5_000.0, 6_000.0], abs=1e-4)

    # R37 P1 #5: CO 2025 annual $12k carries $1,000 into Aug 2026 alongside AR 2026 + third Sept input.
    sim_r37_5 = Simulation(
        situation={
            "people": {
                "ar_p": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_25": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "co_jul": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
                "other_sep": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-09": 500.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ar_p"]},
                "m2": {"members": ["co_25"]},
                "m3": {"members": ["co_jul"]},
                "m4": {"members": ["other_sep"]},
            },
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {"2025": "AR", YEAR: "AR"}},
                "h2": {"members": ["co_25"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h3": {"members": ["co_jul"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h4": {
                    "members": ["other_sep"],
                    "state_code": {"2025": "AR", YEAR: "AR"},
                },
            },
        }
    )
    sim_r37_5_co25_iso = Simulation(
        situation={
            "people": {
                "co_25": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["co_25"]}},
            "households": {
                "h": {"members": ["co_25"], "state_code": {"2025": "CO", YEAR: "CO"}}
            },
        }
    )
    expected_co25_aug = float(
        sim_r37_5_co25_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0]
    )
    assert float(
        sim_r37_5.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            1
        ]
    ) == pytest.approx(expected_co25_aug, abs=1e-2)
    assert [
        float(
            sim_r37_5.calculate("medicaid_ltss_long_term_care_insurance_income", m)[2]
        )
        for m in ("2026-08", "2026-09", "2026-10")
    ] == pytest.approx([1_000.0, 1_000.0, 1_000.0], abs=1e-4)

    # R37 P1 #6: Synthetic carry never overrides auto_carry_over_input_variables=False or an active formula.
    class _LtciFormula250Reform(Reform):
        def apply(self):
            from policyengine_core.variables import Variable

            class medicaid_ltss_long_term_care_insurance_income(Variable):
                def formula(person, period, parameters):
                    return np.full(person.count, 250.0, dtype=np.float32)

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r37_6f = _batch6_sim(
        reform=_LtciFormula250Reform,
        situation={
            "people": {
                "ar_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["ar_p"]}, "m2": {"members": ["co_p"]}},
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r37_6f.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[1]
    ) == pytest.approx(250.0, abs=1e-4)

    class _NoCarryReform(Reform):
        def apply(self):
            self.auto_carry_over_input_variables = False
            self.variables[
                "medicaid_ltss_long_term_care_insurance_income"
            ].uprating = None

    sim_r37_6nc = _batch6_sim(
        reform=_NoCarryReform,
        situation={
            "people": {
                "ar_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "co_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["ar_p"]}, "m2": {"members": ["co_p"]}},
            "households": {
                "h1": {"members": ["ar_p"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["co_p"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r37_6nc.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[1]
    ) == pytest.approx(0.0, abs=1e-4)

    # R38 P1 #2: Repeated parallel axis preserves original insertion position
    # (calendar year, July-start year, calendar year again -> July [$1,000, $2,000]).
    sim_r38_2 = Simulation(
        situation={
            "people": {"a": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 6_000.0,
                        "max": 6_000.0,
                        "period": "2026",
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 18_000.0,
                        "max": 18_000.0,
                        "period": "year:2026-07:1",
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "2026",
                        "index": 0,
                    },
                ]
            ],
        }
    )
    assert list(
        sim_r38_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    # R38 P1 #3: Same-unit multi-month input ("month:2026-06:2": $2,000) is NOT
    # divided when batched with another applicant's July input.
    sim_r38_3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 2_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        sim_r38_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([2_000.0, 500.0], abs=1e-4)

    # R38 P1 #4: Lone noncanonical axis ("year:2026:1") with set_input=None succeeds.
    sim_r38_4 = _batch6_sim(
        reform=_NoSetInputLtciReform,
        situation={
            "people": {"a": {"age": {YEAR: 75}}},
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "period": "year:2026:1",
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 2_000.0], abs=1e-4)

    # R38 P1 #5: Under set_input=None, same-unit month:2026-01:8 beats year:2026-02:1
    # AND static 2026 copy does not mask later-start year:2026-02:1 sweep.
    class _NoSetNoUprateReform(Reform):
        def apply(self):
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.set_input = None
            v.uprating = None

    sim_r38_5a = _batch6_sim(
        reform=_NoSetNoUprateReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 5_000.0,
                        "max": 6_000.0,
                        "period": "month:2026-01:8",
                        "index": 0,
                    },
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "period": "year:2026-02:1",
                        "index": 0,
                    },
                ]
            ],
        },
    )
    assert list(
        sim_r38_5a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([5_000.0, 6_000.0], abs=1e-4)

    sim_r38_5b = _batch6_sim(
        reform=_NoSetNoUprateReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 1_500.0,
                        "period": "year:2026-02:1",
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_5b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([1_000.0, 1_500.0], abs=1e-4)

    # R38 P1 #6: set_input=None respects auto_carry_over=False (0.0) and active
    # monthly formula ($750) even when another applicant supplies a July input.
    class _NoSetNoCarryReform(Reform):
        def apply(self):
            self.auto_carry_over_input_variables = False
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.set_input = None
            v.uprating = None

    sim_r38_6a = _batch6_sim(
        reform=_NoSetNoCarryReform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_6a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([0.0, 0.0], abs=1e-4)

    from policyengine_us.model_api import (
        MONTH,
        USD,
        Person,
        Variable,
        set_input_divide_by_period,
    )

    class _NoSetFormula750Reform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS LTCI income (test no-set formula)"
                definition_period = MONTH
                unit = USD
                default_value = 0
                set_input = None

                def formula(person, period, parameters):
                    return np.full(person.count, 750.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r38_6b = _batch6_sim(
        reform=_NoSetFormula750Reform,
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 1_000.0,
                        "max": 2_000.0,
                        "period": YEAR,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert list(
        sim_r38_6b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[
            0::2
        ]
    ) == pytest.approx([750.0, 750.0], abs=1e-4)

    # R38 P1 #7: Cross-year 2025 annual sweep ($12k-$24k) and static $12k carry &
    # uprate identically to isolated Core into August 2026 alongside unrelated 2026 rewrite.
    sim_r38_7_iso = Simulation(
        situation={
            "people": {
                "co_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["co_p"]}},
            "households": {
                "h": {"members": ["co_p"], "state_code": {"2025": "CO", YEAR: "CO"}}
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "2025",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    expected_co_aug = list(
        sim_r38_7_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )
    )
    sim_r38_7_mix = Simulation(
        situation={
            "people": {
                "co_p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                },
                "co_stat": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "ar_p": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        YEAR: 12_000.0,
                        "2026-07": 1_000.0,
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["co_p"]},
                "m2": {"members": ["co_stat"]},
                "m3": {"members": ["ar_p"]},
            },
            "households": {
                "h1": {"members": ["co_p"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {
                    "members": ["co_stat"],
                    "state_code": {"2025": "CO", YEAR: "CO"},
                },
                "h3": {"members": ["ar_p"], "state_code": {"2025": "AR", YEAR: "AR"}},
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_long_term_care_insurance_income",
                        "count": 2,
                        "min": 12_000.0,
                        "max": 24_000.0,
                        "period": "2025",
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r38_7_mix.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0::3]
    ) == pytest.approx(expected_co_aug, abs=1e-2)
    assert list(
        sim_r38_7_mix.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[1::3]
    ) == pytest.approx([expected_co_aug[0], expected_co_aug[0]], abs=1e-2)
    assert list(
        sim_r38_7_mix.calculate("is_medicaid_ltss_income_eligible", "2026-08")[
            0::3
        ].astype(bool)
    ) == [True, True]

    # R38 P1 #8: Reformed formula LTCI updates live after set_input on employment_income,
    # AND parameter-backed adds item evaluates to SSI FBR ($994) in mixed simulation.
    class _EmpFormulaLtciReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS LTCI income (test emp formula)"
                definition_period = MONTH
                unit = USD
                default_value = 0
                set_input = set_input_divide_by_period

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) * 0.01

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r38_8a = _batch6_sim(
        reform=_EmpFormulaLtciReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        YEAR: 12_000.0,
                        "2026-07": 1_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}, "employment_income": {YEAR: 10_000.0}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert float(
        sim_r38_8a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(100.0, abs=1e-4)
    sim_r38_8a.set_input("employment_income", YEAR, [0.0, 20_000.0])
    assert float(
        sim_r38_8a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(200.0, abs=1e-4)

    class _ParamAddsLtciReform(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "Medicaid LTSS LTCI income (test param adds)"
                definition_period = MONTH
                unit = USD
                default_value = 0
                set_input = set_input_divide_by_period
                adds = ["gov.ssa.ssi.amount.individual"]

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r38_8b = _batch6_sim(
        reform=_ParamAddsLtciReform,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        YEAR: 12_000.0,
                        "2026-07": 1_000.0,
                    },
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert float(
        sim_r38_8b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(994.0, abs=1e-4)

    # R38 P1 #9: Annual set_input succeeds when B only explicitly supplied July
    # (despite A's rewritten 12 months), filling B's remaining 11 months at $1,000.
    sim_r38_9 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 1_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    sim_r38_9.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [12_000.0, 12_000.0]
    )
    assert list(
        sim_r38_9.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")
    ) == pytest.approx([1_000.0, 1_000.0], abs=1e-4)
    with pytest.raises(ValueError):
        sim_r38_9.set_input(
            "medicaid_ltss_long_term_care_insurance_income", YEAR, [15_000.0, 12_000.0]
        )

    # R38 P2 #1: Contradictory static 12-month + annual total AND out-of-range
    # parallel annual axis are preserved for Core to reject (never silently dropped).
    all_12_contra = {f"2026-{m:02d}": 1_000.0 for m in range(1, 13)}
    all_12_contra[YEAR] = 24_000.0
    with pytest.raises(ValueError):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": all_12_contra,
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
            }
        )
    with pytest.raises(Exception):
        Simulation(
            situation={
                "people": {"a": {"age": {YEAR: 75}}},
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 800.0,
                            "max": 1_000.0,
                            "period": PERIOD,
                            "index": 0,
                        },
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "count": 2,
                            "min": 12_000.0,
                            "max": 24_000.0,
                            "period": YEAR,
                            "index": 5,
                        },
                    ]
                ],
            }
        )

    # R37 P2 #1: Fresh-interpreter check verifies malformed first axis build clears
    # _PENDING_LTCI_MULTIDIM before any earlier axis build has installed hooks.
    import subprocess
    import sys

    fresh_code = (
        "import pytest\n"
        "from policyengine_core.errors import SituationParsingError\n"
        "from policyengine_us import Simulation\n"
        "from policyengine_us.system import _PENDING_LTCI_MULTIDIM\n"
        "with pytest.raises(SituationParsingError):\n"
        "    Simulation(situation={\n"
        "        'people': {'a': {'age': {'2026': 75}, 'medicaid_ltss_long_term_care_insurance_income': {'2026-07': 500.0}}},\n"
        "        'marital_units': {'m': {'members': ['a', 'missing_person']}},\n"
        "        'households': {'h': {'members': ['a'], 'state_code': {'2026': 'AR'}}},\n"
        "        'axes': [[{'name': 'medicaid_ltss_long_term_care_insurance_income', 'period': '2026', 'index': 0, 'min': 12000.0, 'max': 24000.0, 'count': 2}]],\n"
        "    })\n"
        "assert _PENDING_LTCI_MULTIDIM.get() is None\n"
    )
    proc_fresh = subprocess.run(
        [sys.executable, "-c", fresh_code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_fresh.returncode == 0, proc_fresh.stderr

    # R39 P1 #2: Cross-year divided LTCI isolation — A's 2025 $12,000 annual LTCI
    # still carries/uprates to $1,047.04 in Aug 2026 alongside B's 2026 $24,000.
    sim_r39_2_iso = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        }
    )
    sim_r39_2_mix = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {"2026": 24_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    iso_aug = float(
        sim_r39_2_iso.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0]
    )
    mix_aug = float(
        sim_r39_2_mix.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-08"
        )[0]
    )
    assert mix_aug == pytest.approx(iso_aug, abs=0.01)
    assert bool(
        sim_r39_2_mix.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    ) is bool(sim_r39_2_iso.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])

    # R39 P1 #3: Raw annual update under set_input=None updates synthetic July row.
    class _NoSetNoFormulaLtciR39(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                label = "LTCI no set_input no formula R39"
                definition_period = MONTH
                set_input = None
                default_value = 0.0

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r39_3 = _batch6_sim(
        reform=_NoSetNoFormulaLtciR39,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert list(
        sim_r39_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([12_000.0, 500.0])
    sim_r39_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [15_000.0, 12_000.0]
    )
    assert list(
        sim_r39_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([15_000.0, 500.0])

    # R39 P2 #4: 1-point out-of-range LTCI axis (index=5, count=1) raises ValueError.
    with pytest.raises(ValueError):
        Simulation(
            situation={
                "people": {
                    "a": {
                        "age": {YEAR: 75},
                        "medicaid_ltss_long_term_care_insurance_income": {
                            PERIOD: 500.0
                        },
                    }
                },
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "period": YEAR,
                            "index": 5,
                            "min": 0.0,
                            "max": 0.0,
                            "count": 1,
                        }
                    ]
                ],
            }
        )

    # R39 P2 #5: Wrong-length annual array [12000] on 2-person sim raises ValueError.
    sim_r39_5 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    with pytest.raises(ValueError):
        sim_r39_5.set_input(
            "medicaid_ltss_long_term_care_insurance_income", YEAR, [12_000.0]
        )

    # R40 P1 #1 + R41 P2 #3 + R42 P2 #1: Start with nonpregnant spouse's MAGI flag
    # supplied (True) and pregnant spouse's omitted (inferred MAGI via
    # is_pregnant_for_medicaid) so marker starts [True, False]; calling
    # set_input("ky_medicaid_ltss_receives_magi_medicaid", ..., [False, False])
    # sets the explicit marker to [True, True] and routes both spouses to UNMODELED
    # (if marker registration were disabled, marker would stay [True, False] and
    # pregnant spouse would remain SPECIAL_INCOME).
    sim_r40_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 35},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "ky_medicaid_ltss_receives_magi_medicaid": {PERIOD: True},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        PERIOD: False
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "b": {
                    "age": {YEAR: 32},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_pregnant": {YEAR: True},
                    "ky_medicaid_ltss_is_month_of_institutional_separation": {
                        PERIOD: False
                    },
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
            },
            "marital_units": {
                "m": {
                    "members": ["a", "b"],
                    "ky_medicaid_ltss_spouses_share_same_room": {PERIOD: True},
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        PERIOD: True
                    },
                }
            },
            "households": {"h": {"members": ["a", "b"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert list(
        sim_r40_1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME"]
    sim_r40_1.set_input(
        "ky_medicaid_ltss_receives_magi_medicaid", PERIOD, [False, False]
    )
    assert list(
        sim_r40_1.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]

    # R40 P1 #2: Raw two-month LTCI input (month:2026-06:2) for B does not erase
    # A's 2025 -> 2026-07 uprated carry ($1,047.04) in CO.
    class _UprateLtciR40(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                uprating = "gov.ssa.uprating"

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r40_2 = _batch6_sim(
        reform=_UprateLtciR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        },
    )
    sim_r40_2_solo = _batch6_sim(
        reform=_UprateLtciR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}}
            },
        },
    )
    solo_a = float(
        sim_r40_2_solo.calculate(
            "medicaid_ltss_long_term_care_insurance_income", PERIOD
        )[0]
    )
    ltci_r40_2 = sim_r40_2.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert solo_a > 1_020.0
    assert float(ltci_r40_2[0]) == pytest.approx(solo_a, abs=0.05)
    assert float(ltci_r40_2[1]) == pytest.approx(500.0, abs=0.01)

    # R40 P1 #3: Raw annual set_input=None update to 2025 neither overwrites newer
    # 2026 annual $24,000 nor uprates cross-unit annual->month carry ($15,000 exact).
    class _RawAnnualUprateR40(Reform):
        def apply(self):
            v = self.variables["medicaid_ltss_long_term_care_insurance_income"]
            v.set_input = None
            v.uprating = "gov.ssa.uprating"

    sim_r40_3a = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025": 12_000.0,
                        "2026": 24_000.0,
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "AR", YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {"2025": "AR", YEAR: "AR"}},
            },
        },
    )
    sim_r40_3a.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2025", [15_000.0, 0.0]
    )
    assert float(
        sim_r40_3a.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(24_000.0, abs=0.01)

    sim_r40_3b = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2025": 12_000.0},
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "AR", YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {"2025": "AR", YEAR: "AR"}},
            },
        },
    )
    sim_r40_3b.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2025", [15_000.0, 0.0]
    )
    assert float(
        sim_r40_3b.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(15_000.0, abs=0.01)

    # R40 P2 #4: Boolean LTCI axis index (True) raises ValueError.
    with pytest.raises(ValueError):
        Simulation(
            situation={
                "people": {"a": {"age": {YEAR: 75}}},
                "marital_units": {"m": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_long_term_care_insurance_income",
                            "period": YEAR,
                            "index": True,
                            "min": 0.0,
                            "max": 0.0,
                            "count": 1,
                        }
                    ]
                ],
            }
        )

    # R41 P1 #1 & #2: Unrelated non-divisible two-month inputs (A Mar-Apr $1,000 + B Jun-Jul $500)
    # preserve A's uprated carry in July (~$1,047.04) and raw set_input on B's Jun-Jul ($700)
    # updates July to $700.
    sim_r41_12 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_900.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-03:2": 1_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    ltci_r41_init = sim_r41_12.calculate(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD
    )
    assert float(ltci_r41_init[0]) == pytest.approx(1_000.0, abs=0.01)
    assert float(ltci_r41_init[1]) == pytest.approx(500.0, abs=0.01)
    assert bool(sim_r41_12.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert not bool(sim_r41_12.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])
    sim_r41_12.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "month:2026-06:2", [0.0, 700.0]
    )
    assert float(
        sim_r41_12.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[1]
    ) == pytest.approx(700.0, abs=0.01)
    assert bool(sim_r41_12.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R41 P1 #3: Same-unit monthly uprating (Dec 2025 -> Jul 2026) takes precedence over
    # cross-unit raw annual (2026) even when another applicant adds a July input.
    sim_r41_3 = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025-12": 1_000.0,
                        "2026": 24_000.0,
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r41_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(1_027.65, abs=0.5)
    assert not bool(sim_r41_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R42 P1 #1: Cross-year LTCI span (2025-12..2026-01, $1,000) preserves Core
    # uprating ($1,047.04 in Jan 2026 -> CO eligible at $4,015 gross) alongside B.
    sim_r42_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-01": 4_015.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2025-12:2": 1_000.0
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {"2026-01": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-01": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-01": 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-01": 500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r42_1.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")[
            0
        ]
    ) == pytest.approx(1_047.04, abs=1.0)
    assert bool(sim_r42_1.calculate("is_medicaid_ltss_income_eligible", "2026-01")[0])
    # R43 P2: Updating the cross-year Dec-Jan span to $1,200 must also update
    # January with Core uprating ($1,256.45).
    sim_r42_1.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2025-12:2",
        [1_200.0, 0.0],
    )
    assert float(
        sim_r42_1.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")[
            0
        ]
    ) == pytest.approx(1_256.45, abs=1.0)

    # R42 P1 #2: Explicit July input for A ($1,000) alongside B's raw June-July span
    # ($500): updating raw month:2026-06:2 to [0, 700] updates B's July to $700
    # (flipping B CO-eligible at $3,600 gross) while keeping A at $1,000.
    sim_r42_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 1_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert not bool(sim_r42_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])
    sim_r42_2.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "month:2026-06:2", [0.0, 700.0]
    )
    assert list(
        sim_r42_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 700.0], abs=0.01)
    assert bool(sim_r42_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R42 P1 #3: Under set_input=None and SSA uprating, A's raw 2025 ($12,000) and
    # 2026 ($24,000) annual inputs yield $24,000 in July 2026 alongside B's June-July
    # 2025 span (not shadowed by synthetic 2025 monthly carry -> CO eligible at $16,500).
    sim_r42_3 = _batch6_sim(
        reform=_RawAnnualUprateR40,
        situation={
            "people": {
                "a": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 16_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025": 12_000.0,
                        YEAR: 24_000.0,
                    },
                },
                "b": {
                    "age": {"2025": 74, YEAR: 75},
                    "is_ssi_aged_blind_disabled": {"2025": True, YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2025-06:2": 500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {"2025": "CO", YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {"2025": "CO", YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_r42_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(24_000.0, abs=0.01)
    assert bool(sim_r42_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R43 P1 #4: Extending sim_r42_3 into Jan 2027 must carry A's raw 2026 annual
    # $24,000 (not uprate synthesized 2026-12 to $24,868.50), and a live 2027 annual
    # set_input of $36,000 must immediately update Jan 2027 to $36,000.
    assert float(
        sim_r42_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-01")[
            0
        ]
    ) == pytest.approx(24_000.0, abs=0.01)
    sim_r42_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2027", [36_000.0, 0.0]
    )
    assert float(
        sim_r42_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2027-01")[
            0
        ]
    ) == pytest.approx(36_000.0, abs=0.01)

    # R43 P1 #1: Arkansas preserves B's qualifying $700 June-July LTCI span alongside
    # A's exact July LTCI input ($3,600 gross -> $2,900 countable -> eligible).
    sim_r43_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 500.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 700.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_r43_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[1]
    ) == pytest.approx(2_900.0, abs=0.01)
    assert bool(sim_r43_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[1])

    # R43 P1 #2: Newer exact June LTCI ($500) must beat older Jan-Aug span ($1,000)
    # in July for A even when B supplies an exact July input ($3,700 gross -> ineligible).
    sim_r43_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0,
                        "2026-06": 500.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r43_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(500.0, abs=0.01)
    assert not bool(sim_r43_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # R43 P1 #3: Exact June LTCI ($200) must not block live updates to a same-start
    # June-July span ($500 -> $700) from propagating to A's July when B has exact July.
    sim_r43_3 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": 200.0,
                        "month:2026-06:2": 500.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_r43_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(500.0, abs=0.01)
    sim_r43_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2026-06:2",
        [700.0, 0.0],
    )
    assert float(
        sim_r43_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(700.0, abs=0.01)
    assert bool(sim_r43_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round44_regressions():
    """Verify all 4 Batch 6 Round-44 P1 fixes."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: AR applicant with $3,700 July gross, $500 Jan-Aug span, $1,000 June-only input,
    # alongside B's exact July input must exclude ONLY the qualifying $500 Jan-Aug amount
    # ($3,200 countable > $2,982 -> False), never the carried June $1,000.
    sim_p1_1 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 500.0,
                        "2026-06": 1_000.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 200.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert float(
        sim_p1_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_200.0, abs=0.01)
    assert not bool(sim_p1_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: CO applicant A ($200 May, $500 Jun-Jul span) alongside B's exact June input:
    # live update of month:2026-06:2 to $700 must keep A's June at $200 (failing at $3,600 gross).
    sim_p1_2 = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_600.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-05": 200.0,
                        "month:2026-06:2": 500.0,
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    assert float(
        sim_p1_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            0
        ]
    ) == pytest.approx(200.0, abs=0.01)
    sim_p1_2.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2026-06:2",
        [700.0, 0.0],
    )
    assert float(
        sim_p1_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[
            0
        ]
    ) == pytest.approx(200.0, abs=0.01)
    assert not bool(
        sim_p1_2.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0]
    )

    # P1 #3: Divided annual input ($8,400 -> $700/mo) for A must NOT suppress B's reformed $750 monthly LTCI formula.
    class _Ltci750MonthlyR44(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $750 LTCI R44"

                def formula(person, period, parameters):
                    return np.full(person.count, 750.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_p1_3 = _batch6_sim(
        reform=_Ltci750MonthlyR44,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 8_400.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_p1_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 750.0], abs=0.01)
    assert list(
        sim_p1_3.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [True, True]

    # P1 #4: Annual-flow LTCI reform ($12,000 annual input) must divide to $1,000 for July (not $12,000).
    class _LtciAnnualFlowR44(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                label = "Annual flow LTCI R44"

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_p1_4 = _batch6_sim(
        reform=_LtciAnnualFlowR44,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_p1_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([1_000.0, 0.0], abs=0.01)
    assert list(
        sim_p1_4.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    ) == [False, False]


def test_batch6_round45_regressions():
    """Verify all 5 Batch 6 Round-45 P1 fixes."""
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import USD, Person, set_input_divide_by_period

    YEAR = "2026"
    PERIOD = "2026-07"

    class _AnnualFlowLtciR45(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                unit = USD
                set_input = set_input_divide_by_period
                label = "Annual-flow LTCI R45"

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    # P1 #1: AR under annual-flow reform ($12,000/yr) deducts $1,000 in July (not $12,000).
    sim_1 = _batch6_sim(
        reform=_AnnualFlowLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 4_500.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_500.0, abs=0.01)
    assert not bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: AR after LTCI abolition (gov.abolitions) or neutralization reform must NOT restore LTCI from stored span.
    from policyengine_core.parameters import Parameter as CoreParameter

    class _AbolishParamLtciR45(Reform):
        def apply(self):
            def _add_ab(params):
                if (
                    "medicaid_ltss_long_term_care_insurance_income"
                    not in params.gov.abolitions.children
                ):
                    params.gov.abolitions.add_child(
                        "medicaid_ltss_long_term_care_insurance_income",
                        CoreParameter(
                            name="gov.abolitions.medicaid_ltss_long_term_care_insurance_income",
                            data={"values": {"0000-01-01": False, "2026-01-01": True}},
                        ),
                    )
                else:
                    params.gov.abolitions.medicaid_ltss_long_term_care_insurance_income.update(
                        start="2026-01-01", value=True
                    )
                return params

            self.modify_parameters(_add_ab)

    sim_2a = _batch6_sim(
        reform=_AbolishParamLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_2a.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_2a.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    class _AbolishLtciR45(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_long_term_care_insurance_income")

    sim_2 = _batch6_sim(
        reform=_AbolishLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_2.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #3: With uprating enabled & carry disabled, updating June-start span must NOT raise June from $0 to $700.
    class _UpratingNoCarryLtciR45(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                uprating = "gov.ssa.ssi.benefit_rate.individual"
                label = "Uprating LTCI R45"

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)
            self.auto_carry_over_input_variables = False

    sim_3 = _batch6_sim(
        reform=_UpratingNoCarryLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-06": 3_600.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-06:2": 500.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-06": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-06": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-06": 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-06": 300.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[0]
    ) == pytest.approx(0.0, abs=0.01)
    sim_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "month:2026-06:2",
        [700.0, 0.0],
    )
    assert float(
        sim_3.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-06")[0]
    ) == pytest.approx(0.0, abs=0.01)
    assert not bool(sim_3.calculate("is_medicaid_ltss_income_eligible", "2026-06")[0])

    # P1 #4: Live annual update accepts B's first explicit input ($12,000 -> $1,000/mo) after B was formula-filled.
    class _Ltci750MonthlyR45(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                label = "Fixed $750 LTCI R45"

                def formula(person, period, parameters):
                    return np.full(person.count, 750.0, dtype=np.float32)

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_4 = _batch6_sim(
        reform=_Ltci750MonthlyR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 8_400.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 750.0], abs=0.01)
    sim_4.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [8_400.0, 12_000.0]
    )
    assert list(
        sim_4.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 1_000.0], abs=0.01)

    # P1 #5: Staggered annual inputs (A in 2026, B in 2027) under annual-flow reform must NOT divide A twice.
    sim_5 = _batch6_sim(
        reform=_AnnualFlowLtciR45,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {YEAR: 12_000.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2027": 6_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_5.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    assert float(
        sim_5.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_600.0, abs=0.01)
    assert bool(sim_5.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])


def test_batch6_round46_regressions():
    """Verify Batch 6 Round-46 P1 regressions (annual-flow multi-month span +
    unrelated monthly input; AR LTCI past end date; child branch annual LTCI override)."""
    from policyengine_core.holders import set_input_divide_by_period
    from policyengine_core.periods import MONTH, YEAR as YEAR_UNIT
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Annual-flow reform with A on month:2026-01:2 ($12,000) and B on 2026-02 ($1,200)
    # must NOT rewrite A's span into two $6,000 monthly inputs (July must stay $1,000 -> $2,600 eligible).
    class _AnnualFlowLtciR46(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = YEAR_UNIT
                quantity_type = QuantityType.FLOW
                set_input = set_input_divide_by_period
                default_value = 0.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_1 = _batch6_sim(
        reform=_AnnualFlowLtciR46,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_600.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:2": 12_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-02": 1_200.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert float(
        sim_1.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)[0]
    ) == pytest.approx(1_000.0, abs=0.01)
    assert float(
        sim_1.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(2_600.0, abs=0.01)
    assert bool(sim_1.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])

    # P1 #2: AR must NOT deduct LTCI after the reformed variable ends (end = "2026-06-30")
    # even when a stored $1,000 span covers Jan-Aug.
    class _EndedLtciR46(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                end = "2026-06-30"
                default_value = 0.0

                def formula(person, period, parameters):
                    return 0.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_2 = _batch6_sim(
        reform=_EndedLtciR46,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-06": 1_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert list(
        sim_2.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([3_700.0, 3_700.0], abs=0.01)
    assert not any(
        sim_2.calculate("is_medicaid_ltss_income_eligible", PERIOD).astype(bool)
    )

    # P1 #3: Child branch accepts annual LTCI override [9600, 12000] without
    # treating inherited parent markers as already assigned on the child.
    class _FormulaLtciR46(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                set_input = set_input_divide_by_period
                default_value = 0.0

                def formula(person, period, parameters):
                    return 750.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_3 = _batch6_sim(
        reform=_FormulaLtciR46,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-01": 700.0},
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
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    sim_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [8_400.0, 12_000.0]
    )
    child_3 = sim_3.get_branch("child_r46")
    child_3.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [9_600.0, 12_000.0]
    )
    assert list(
        child_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([800.0, 1_000.0], abs=0.01)
    assert list(
        sim_3.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 1_000.0], abs=0.01)


def test_batch6_round47_regressions():
    """Verify Batch 6 Round-47 fixes (P1 #1 annual-flow LTCI span + Dec 2025 without Inconsistent input, P1 #2 child-branch formula-filled LTCI marker sync, P1 #3 AR expired LTCI with nonzero default_value, P1 #4 AR covering-span defined_for gate, P2 #1 low-level derived=False cache write excluded via get_stored_input, P2 #2 OK csra_cents preserved alongside unrelated dollar override)."""
    import gc

    from policyengine_core.periods import MONTH, YEAR as PE_YEAR, period as pe_period
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import QuantityType, Variable
    from policyengine_us.entities import Person

    YEAR = "2026"
    PERIOD = "2026-07"

    # P1 #1: Annual-flow LTCI with month:2026-01:2 ($12k) + Dec 2025 ($1.2k) constructs cleanly.
    class _AnnualFlowLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = PE_YEAR
                quantity_type = QuantityType.FLOW
                default_value = 0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_1 = _batch6_sim(
        reform=_AnnualFlowLtciR47,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:2": 12_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2025-12": 1_200.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert (
        sim_1.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
        is not None
    )
    del sim_1
    gc.collect()

    # P1 #2: Unrelated child-branch employment_income update keeps annual LTCI override at [800, 1000].
    class _FormulaLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                default_value = 0

                def formula(person, period, parameters):
                    return person("employment_income", period.this_year) * 0.01

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_2 = _batch6_sim(
        reform=_FormulaLtciR47,
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 10_000.0},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-01": 700.0},
                },
                "b": {
                    "age": {YEAR: 75},
                    "employment_income": {YEAR: 10_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    child_2 = sim_2.get_branch("child_r47_emp")
    child_2.set_input("employment_income", YEAR, [20_000.0, 20_000.0])
    assert list(
        child_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")
    ) == pytest.approx([700.0, 200.0], abs=0.01)
    # R48 P2 #1: Rejected annual LTCI update must leave refreshed branch state intact.
    with pytest.raises(ValueError):
        child_2.set_input(
            "medicaid_ltss_long_term_care_insurance_income",
            YEAR,
            [float("nan"), 12_000.0],
        )
    assert list(
        child_2.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-01")
    ) == pytest.approx([700.0, 200.0], abs=0.01)
    child_2.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [9_600.0, 12_000.0]
    )
    assert list(
        child_2.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([800.0, 1_000.0], abs=0.01)
    del child_2, sim_2
    gc.collect()

    # P1 #3: AR LTCI with end="2026-06-30" and default_value=750 deducts $0 in July (not $750).
    class _EndDefaultLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                end = "2026-06-30"
                default_value = 750.0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_3 = _batch6_sim(
        reform=_EndDefaultLtciR47,
        situation={
            "people": {
                "ar": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["ar"]}},
            "households": {"h": {"members": ["ar"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_3.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_3.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_3
    gc.collect()

    # P1 #4: AR covering-span lookup honors defined_for (is_disabled=False -> $0 deduction).
    class _DefinedForLtciR47(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                defined_for = "is_disabled"
                default_value = 0

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_4 = _batch6_sim(
        reform=_DefinedForLtciR47,
        situation={
            "people": {
                "ar": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "is_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 3_700.0},
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "month:2026-01:8": 1_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["ar"]}},
            "households": {"h": {"members": ["ar"], "state_code": {YEAR: "AR"}}},
        },
    )
    assert float(
        sim_4.calculate("medicaid_ltss_individual_countable_income", PERIOD)[0]
    ) == pytest.approx(3_700.0, abs=0.01)
    assert not bool(sim_4.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    del sim_4
    gc.collect()

    # P2 #1: Low-level put_in_cache(derived=False) excluded from annual LTCI override via get_stored_input.
    sim_5 = Simulation(
        situation={
            "people": {
                "a": {"age": {YEAR: 75}},
                "b": {"age": {YEAR: 75}},
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    ltci_h5 = sim_5.get_holder("medicaid_ltss_long_term_care_insurance_income")
    ltci_h5.put_in_cache(
        np.array([975.0, 1_500.0], dtype=np.float32),
        pe_period("2026-02"),
        derived=False,
    )
    sim_5.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [8_400.0, 12_000.0]
    )
    assert list(
        sim_5.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([700.0, 1_000.0], abs=0.01)
    del sim_5
    gc.collect()

    # P2 #2: OK exact-cent CSRA ($90,000) reports $90,000 alongside unrelated dollar override.
    sim_6 = Simulation(
        situation={
            "people": {
                "ok_cents": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                    "medicaid_ltss_countable_resources": {PERIOD: 92_000.0},
                },
                "other_dollar": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra": {PERIOD: 50_000.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 52_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_cents"]},
                "m2": {"members": ["other_dollar"]},
            },
            "households": {
                "h1": {"members": ["ok_cents"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_dollar"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert float(sim_6.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        90_000.0, abs=0.01
    )
    assert bool(sim_6.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    # R48 P2 #2: Live cents update refreshes reported medicaid_ltss_csra (and child branches).
    child_6 = sim_6.get_branch("child_r48_csra")
    child_6.set_input("medicaid_ltss_csra_cents", PERIOD, [9_500_000, -1])
    assert list(child_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [95_000.0, 50_000.0], abs=0.01
    )
    assert list(sim_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [90_000.0, 50_000.0], abs=0.01
    )
    sim_6.set_input("medicaid_ltss_csra_cents", PERIOD, [9_500_000, -1])
    assert list(sim_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [95_000.0, 50_000.0], abs=0.01
    )
    assert bool(sim_6.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    # R49 P2 #2a: Clearing cents award to -1 restores the published federal $32,532 minimum (not $0) alongside unrelated dollar override.
    sim_6.set_input("medicaid_ltss_csra_cents", PERIOD, [-1, -1])
    assert list(sim_6.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [32_532, 50_000.0], abs=0.01
    )
    del child_6, sim_6
    gc.collect()

    # R49 P2 #1: Annual LTCI set_input accepts valid Core string expression "8400 / 2" -> $350/mo.
    sim_r49_expr = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        },
    )
    sim_r49_expr.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, "8400 / 2"
    )
    assert float(
        sim_r49_expr.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-01"
        )[0]
    ) == pytest.approx(350.0, abs=0.01)
    del sim_r49_expr
    gc.collect()

    # R49 P2 #2b: defined_for reform excludes ok_cents ($0, not $90,000) even alongside unrelated dollar override.
    from policyengine_core.reforms import Reform
    from policyengine_core.variables import Variable
    from policyengine_us.model_api import MONTH as PE_MONTH, Person

    class _CsraDefinedForR49(Reform):
        def apply(self):
            class r49_csra_allow(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "R49 CSRA defined_for mask"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 80

            class medicaid_ltss_csra(Variable):
                defined_for = "r49_csra_allow"

            if "r49_csra_allow" not in self.variables:
                self.add_variable(r49_csra_allow)
            self.update_variable(medicaid_ltss_csra)

    sim_r49_df = _batch6_sim(
        reform=_CsraDefinedForR49,
        situation={
            "people": {
                "ok_excluded": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra_cents": {PERIOD: 9_000_000},
                },
                "other_dollar": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_csra": {PERIOD: 50_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ok_excluded"]},
                "m2": {"members": ["other_dollar"]},
            },
            "households": {
                "h1": {"members": ["ok_excluded"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["other_dollar"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(sim_r49_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 50_000.0], abs=0.01
    )
    del sim_r49_df
    gc.collect()

    # R50 P2 #1: Annual LTCI set_input supports Core numexpr expressions ("70 ** 2 - 700")
    # on synthetic-month paths, and a rejected NaN write never mutates _inputs_set,
    # _input_epoch, or macro_cache_read on a refresh-only child branch.
    sim_r50_expr = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "CO"}}},
        },
    )
    sim_r50_expr.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        pe_period(PERIOD), [0.0], branch_name="default"
    )
    sim_r50_expr.get_holder("medicaid_ltss_ltci_explicit_input_marker").set_input(
        pe_period(PERIOD), [False], branch_name="default"
    )
    sim_r50_expr.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, "70 ** 2 - 700"
    )
    assert float(
        sim_r50_expr.calculate(
            "medicaid_ltss_long_term_care_insurance_income", "2026-01"
        )[0]
    ) == pytest.approx(350.0, abs=0.01)
    # Refresh-only child branch: rejected NaN must leave _inputs_set, _input_epoch,
    # and macro_cache_read completely untouched.
    sim_r50_nan = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m1": {"members": ["a"]}},
            "households": {"h1": {"members": ["a"], "state_code": {YEAR: "AR"}}},
        },
    )
    child_nan = sim_r50_nan.get_branch("child_r50_nan")
    child_nan.set_input(
        "medicaid_ltss_long_term_care_insurance_income", PERIOD, [400.0]
    )
    ltci_h_nan = child_nan.get_holder("medicaid_ltss_long_term_care_insurance_income")
    ltci_h_nan._ltss_formula_refresh_only = {(child_nan.branch_name, pe_period(PERIOD))}
    child_nan.macro_cache_read = True
    pre_inputs_set = getattr(child_nan, "_inputs_set", None)
    pre_epoch = getattr(child_nan, "_input_epoch", None)
    with pytest.raises(ValueError):
        child_nan.set_input(
            "medicaid_ltss_long_term_care_insurance_income", YEAR, [float("nan")]
        )
    assert getattr(child_nan, "_inputs_set", None) == pre_inputs_set
    assert getattr(child_nan, "_input_epoch", None) == pre_epoch
    assert child_nan.macro_cache_read is True
    del child_nan, sim_r50_nan, sim_r50_expr
    gc.collect()

    # R50 P2 #2: Mixed CSRA reporting matches solo Core under (a) defined_for excluding
    # all non-override rows (formula must not run), (b) variadic *args formula
    # (co_argcount == 2 -> 2 args, returning 123), and (c) adds reform (returning 43210).
    class _CsraR50DefinedForSkip(Reform):
        def apply(self):
            class r50_allow_none(Variable):
                value_type = bool
                entity = Person
                definition_period = PE_MONTH
                label = "R50 defined_for skip"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 90

            class medicaid_ltss_csra(Variable):
                defined_for = "r50_allow_none"

                def formula_2026_01_01(person, period, parameters):
                    raise RuntimeError("must not run when non-override rows excluded")

            if "r50_allow_none" not in self.variables:
                self.add_variable(r50_allow_none)
            self.update_variable(medicaid_ltss_csra)

    class _CsraR50Variadic(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                def formula_2026_01_01(person, period, *args):
                    return 123.0 if len(args) == 0 else 456.0

            self.update_variable(medicaid_ltss_csra)

    class _CsraR50Adds(Reform):
        def apply(self):
            class r50_csra_addend(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "R50 CSRA addend"

                def formula(person, period, parameters):
                    return 43_210.0

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = PE_MONTH
                label = "CSRA adds reform"
                adds = ["r50_csra_addend"]

            if "r50_csra_addend" not in self.variables:
                self.add_variable(r50_csra_addend)
            self.replace_variable(medicaid_ltss_csra)

    _r50_mixed_sit = {
        "people": {
            "ok_non_override": {
                "age": {YEAR: 75},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
            },
            "other_dollar": {
                "age": {YEAR: 95},
                "is_ssi_aged_blind_disabled": {YEAR: True},
                "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {PERIOD: "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                "medicaid_ltss_has_community_spouse": {PERIOD: True},
                "medicaid_ltss_csra": {PERIOD: 50_000.0},
            },
        },
        "marital_units": {
            "m1": {"members": ["ok_non_override"]},
            "m2": {"members": ["other_dollar"]},
        },
        "households": {
            "h1": {"members": ["ok_non_override"], "state_code": {YEAR: "OK"}},
            "h2": {"members": ["other_dollar"], "state_code": {YEAR: "OK"}},
        },
    }
    sim_r50_df = _batch6_sim(reform=_CsraR50DefinedForSkip, situation=_r50_mixed_sit)
    assert list(sim_r50_df.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [0.0, 50_000.0], abs=0.01
    )
    # Round-52 P2 #1a: CSRA resource eligibility must not invoke formula when
    # all non-overridden rows are excluded by defined_for.
    assert list(
        sim_r50_df.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)
    ) == [True, True]
    sim_r50_var = _batch6_sim(reform=_CsraR50Variadic, situation=_r50_mixed_sit)
    assert list(sim_r50_var.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [123.0, 50_000.0], abs=0.01
    )
    sim_r50_adds = _batch6_sim(reform=_CsraR50Adds, situation=_r50_mixed_sit)
    assert list(sim_r50_adds.calculate("medicaid_ltss_csra", PERIOD)) == pytest.approx(
        [43_210.0, 50_000.0], abs=0.01
    )
    del sim_r50_df, sim_r50_var, sim_r50_adds
    gc.collect()

    # Round-52 P2 #1b: AR countable income must not invoke LTCI formula when
    # all non-overridden rows are excluded by defined_for.
    class _LtciR52DefinedForSkip(Reform):
        def apply(self):
            class is_over_80_ltci_r52(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "Over 80 LTCI R52 helper"
                default_value = False

                def formula(person, period, parameters):
                    return person("age", period.this_year) > 80

            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Medicaid LTSS LTCI income (R52 defined_for test)"
                defined_for = "is_over_80_ltci_r52"
                default_value = 0

                def formula(person, period, parameters):
                    raise RuntimeError("LTCI formula must not run when excluded")

            if "is_over_80_ltci_r52" not in self.variables:
                self.add_variable(is_over_80_ltci_r52)
            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r52_ar_df = _batch6_sim(
        reform=_LtciR52DefinedForSkip,
        situation={
            "people": {
                "ar_excl": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                },
                "ar_ov": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 400.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["ar_excl"]},
                "m2": {"members": ["ar_ov"]},
            },
            "households": {
                "h1": {"members": ["ar_excl"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["ar_ov"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    assert list(
        sim_r52_ar_df.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([0.0, 400.0], abs=0.01)
    assert list(
        sim_r52_ar_df.calculate("medicaid_ltss_individual_countable_income", PERIOD)
    ) == pytest.approx([2_000.0, 0.0], abs=0.01)
    del sim_r52_ar_df
    gc.collect()

    # Round-52 P2 #2: Formula-free CSRA reporting preserves Jan $200 carry-forward
    # in Feb and Mar when another applicant supplies a Feb $50,000 override, and
    # does not reintroduce medicaid_ltss_csra_cents.
    class _CsraR52FormulaFree(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Medicaid LTSS CSRA (R52 formula-free test)"
                default_value = 0

            self.replace_variable(medicaid_ltss_csra)

    sim_r52_ff = _batch6_sim(
        reform=_CsraR52FormulaFree,
        situation={
            "people": {
                "jan_200": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {
                        "2026-01": "NONE",
                        "2026-02": "NONE",
                        "2026-03": "NONE",
                    },
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                        "2026-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_csra": {"2026-01": 200.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 99_999},
                },
                "feb_50k": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-02": "INSTITUTIONAL",
                        "2026-03": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-02": "NONE", "2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-02": 1,
                        "2026-03": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-02": True,
                        "2026-03": True,
                    },
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["jan_200"]},
                "m2": {"members": ["feb_50k"]},
            },
            "households": {
                "h1": {"members": ["jan_200"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["feb_50k"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(sim_r52_ff.calculate("medicaid_ltss_csra", "2026-02")) == pytest.approx(
        [200.0, 50_000.0], abs=0.01
    )
    assert list(sim_r52_ff.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [200.0, 50_000.0], abs=0.01
    )
    del sim_r52_ff
    gc.collect()

    # Round-52 P2 #3: Sparse LTCI filling delegates variadic formula(person, period, *args)
    # to Core _run_formula (passing 2 args, not parameters).
    class _LtciR52Variadic(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = "currency-USD"
                label = "Medicaid LTSS LTCI income (R52 variadic test)"
                default_value = 0

                def formula(person, period, *args):
                    return np.full(
                        person.count,
                        750.0 if len(args) == 0 else 0.0,
                        dtype=np.float32,
                    )

            self.replace_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r52_var = _batch6_sim(
        reform=_LtciR52Variadic,
        situation={
            "people": {
                "co_omitted": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
                "co_explicit": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_long_term_care_insurance_income": {PERIOD: 700.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["co_omitted"]},
                "m2": {"members": ["co_explicit"]},
            },
            "households": {
                "h1": {"members": ["co_omitted"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["co_explicit"], "state_code": {YEAR: "CO"}},
            },
        },
    )
    assert list(
        sim_r52_var.calculate("medicaid_ltss_long_term_care_insurance_income", PERIOD)
    ) == pytest.approx([750.0, 700.0], abs=0.01)
    del sim_r52_var
    gc.collect()

    # Round-52 P2 #4: Ignored annual LTCI write on neutralized or expired variable
    # leaves explicit marker, _inputs_set, and macro_cache_read untouched on child branch.
    class _LtciR52Neutralized(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_long_term_care_insurance_income")

    sim_r52_neut = _batch6_sim(
        reform=_LtciR52Neutralized,
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
        },
    )
    ch_r52_neut = sim_r52_neut.get_branch("ch_r52_neut")
    in_set_before = getattr(ch_r52_neut, "_inputs_set", 0)
    mc_before = getattr(ch_r52_neut, "macro_cache_read", True)
    ch_r52_neut.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [1_200.0]
    )
    assert getattr(ch_r52_neut, "_inputs_set", 0) == in_set_before
    assert getattr(ch_r52_neut, "macro_cache_read", True) == mc_before
    mk_h_neut = ch_r52_neut.get_holder("medicaid_ltss_ltci_explicit_input_marker")
    assert len(mk_h_neut.get_input_periods(branch_name="ch_r52_neut")) == 0
    del ch_r52_neut, sim_r52_neut
    gc.collect()

    # Round-53 P2 #1, #2, #3: Formula-free CSRA carry-forward respects defined_for,
    # Core uprating & raw annual inputs, and updates holder cache (get_array == calculate).
    from policyengine_us.model_api import USD

    class _CsraR53UprateAndDefFor(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "r53_csra_idx" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r53_csra_idx",
                    Parameter(
                        "gov.r53_csra_idx",
                        data={
                            "values": {
                                "2026-01-01": 1.0,
                                "2026-02-01": 1.5,
                                "2026-03-01": 2.0,
                            }
                        },
                    ),
                )

            class r53_csra_elig(Variable):
                value_type = bool
                entity = Person
                definition_period = MONTH
                label = "R53 CSRA defined_for"

                def formula(person, period, parameters):
                    return person("age", period.this_year) >= 80

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                uprating = "gov.r53_csra_idx"
                defined_for = "r53_csra_elig"
                label = "R53 formula-free uprated CSRA"

            if "r53_csra_elig" not in self.variables:
                self.add_variable(r53_csra_elig)
            self.replace_variable(medicaid_ltss_csra)

    sim_r53_csra = _batch6_sim(
        reform=_CsraR53UprateAndDefFor,
        situation={
            "people": {
                "p_jan_excl": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_csra": {"2026-01": 90_000.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 12_345},
                },
                "p_feb_incl": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {
                "m1": {"members": ["p_jan_excl"]},
                "m2": {"members": ["p_feb_incl"]},
            },
            "households": {
                "h1": {"members": ["p_jan_excl"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p_feb_incl"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    mar_c = sim_r53_csra.calculate("medicaid_ltss_csra", "2026-03")
    # Row 0 excluded by defined_for (age 75 < 80 -> 0); row 1 uprated 50k * (2.0/1.5) = 66666.67.
    assert list(mar_c) == pytest.approx([0.0, 66_666.67], abs=0.05)
    # Holder cache matches calculate (P2 #3).
    assert list(
        sim_r53_csra.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([0.0, 66_666.67], abs=0.05)
    del sim_r53_csra
    gc.collect()

    # Round-53 P2 #2: Uprating without defined_for exclusion gives [180000, 66666.67]
    # and raw annual input carries for omitted row.
    class _CsraR53UprateOnly(Reform):
        def apply(self):
            from policyengine_core.parameters import Parameter

            if "r53_csra_idx2" not in self.parameters.gov.children:
                self.parameters.gov.add_child(
                    "r53_csra_idx2",
                    Parameter(
                        "gov.r53_csra_idx2",
                        data={
                            "values": {
                                "2026-01-01": 1.0,
                                "2026-02-01": 1.5,
                                "2026-03-01": 2.0,
                            }
                        },
                    ),
                )

            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                uprating = "gov.r53_csra_idx2"
                label = "R53 uprated CSRA"

            self.replace_variable(medicaid_ltss_csra)

    sim_r53_up = _batch6_sim(
        reform=_CsraR53UprateOnly,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {"2026-01": 90_000.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 12_345},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(sim_r53_up.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [180_000.0, 66_666.671875], abs=1e-4
    )
    del sim_r53_up
    gc.collect()

    class _CsraR53NoFormula(Reform):
        def apply(self):
            class medicaid_ltss_csra(Variable):
                value_type = float
                entity = Person
                definition_period = MONTH
                unit = USD
                set_input = None
                label = "R53 formula-free CSRA"

            self.replace_variable(medicaid_ltss_csra)

    sim_r53_ann = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {YEAR: 90_000.0},
                    "medicaid_ltss_csra_cents": {"2026-02": 12_345},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_r53_ann.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([90_000.0, 50_000.0], abs=0.05)
    del sim_r53_ann
    gc.collect()

    # Round-53 P2 #4: Sparse annual LTCI write with midyear expiration (end="2026-04-30")
    # preserves exact $1,200 annual allocation for both sparse and omitted rows.
    class _LtciR53MidyearEnd(Reform):
        def apply(self):
            class medicaid_ltss_long_term_care_insurance_income(Variable):
                end = "2026-04-30"

            self.update_variable(medicaid_ltss_long_term_care_insurance_income)

    sim_r53_end = _batch6_sim(
        reform=_LtciR53MidyearEnd,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_long_term_care_insurance_income": {"2026-02": 200.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    sim_r53_end.set_input(
        "medicaid_ltss_long_term_care_insurance_income", YEAR, [1_200.0, 1_200.0]
    )
    ltci_end_in_ps = {
        str(p)
        for p in sim_r53_end.get_holder(
            "medicaid_ltss_long_term_care_insurance_income"
        ).get_input_periods()
    }
    assert {f"2026-{m:02d}" for m in range(1, 13)}.issubset(ltci_end_in_ps)
    assert list(
        sim_r53_end.calculate("medicaid_ltss_long_term_care_insurance_income", YEAR)
    ) == pytest.approx([1_200.0, 1_200.0], abs=0.05)
    del sim_r53_end
    gc.collect()

    # Round-54/55 P1 #4 & P2 #1 (Python API / formula-free CSRA reform):
    # (a) Unreformed & formula-free mixed-period CSRA override collision:
    #     p1 annual 2026 $90k + p2 Jan 2026-01 $50k -> in Feb 2026-02, p1 keeps
    #     $90k and passes $50k combined resources; p2 runs statutory formula
    #     (unreformed) or carries $50k (formula-free).
    # (b) Formula-free 2025 ($90k) + 2026 ($50k) + Feb 2026 ($70k) -> March
    #     2026-03 returns [90000, 50000, 70000] across calculate, get_array,
    #     AND medicaid_ltss_csra_resource_eligible.
    sim_r55_mix_unref = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True
                    },
                    "medicaid_ltss_csra": {YEAR: 90_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-02": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-02": 48_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-02": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-02": True
                    },
                    "medicaid_ltss_csra": {"2026-01": 50_000.0},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-02": 200_000.0
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-02": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-02": 90_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r55_mix_unref.calculate("medicaid_ltss_csra", "2026-02")
    ) == pytest.approx([90_000.0, 100_000.0], abs=0.01)
    assert [
        bool(x)
        for x in sim_r55_mix_unref.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-02"
        )
    ] == [True, True]
    del sim_r55_mix_unref

    sim_r55_mix_nf = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {2025: 84, YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_csra": {2025: 90_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-03": 48_000.0
                    },
                },
                "p2": {
                    "age": {2025: 84, YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_csra": {YEAR: 50_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-03": 48_000.0
                    },
                },
                "p3": {
                    "age": {2025: 84, YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_csra": {"2026-02": 70_000.0},
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 2_000.0
                    },
                    "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                        "2026-03": 68_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
                "m3": {"members": ["p3"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {2025: "OK", YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {2025: "OK", YEAR: "OK"}},
                "h3": {"members": ["p3"], "state_code": {2025: "OK", YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_r55_mix_nf.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([90_000.0, 50_000.0, 70_000.0], abs=0.01)
    assert list(
        sim_r55_mix_nf.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([90_000.0, 50_000.0, 70_000.0], abs=0.01)
    assert [
        bool(x)
        for x in sim_r55_mix_nf.calculate(
            "medicaid_ltss_csra_resource_eligible", "2026-03"
        )
    ] == [True, True, True]
    del sim_r55_mix_nf

    # R56 P1 #2b: Runtime set_input("current_pregnancy_month", "2026-07", [0])
    # overrides annual is_pregnant=True even with no pregnancy-month key in situation.
    sim_r56_preg_rt = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert bool(
        sim_r56_preg_rt.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-07"
        )[0]
    )
    sim_r56_preg_rt.set_input("current_pregnancy_month", "2026-07", [0])
    assert not bool(
        sim_r56_preg_rt.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-07"
        )[0]
    )

    # R56 P1 #3: Scalar CSRA with annual default_input_period, annual CSRA axis,
    # and key-order invariance for overlapping annual + 2-month keys.
    sit_r56_scalar = {
        "people": {
            "p1": {
                "age": 85,
                "is_ssi_aged_blind_disabled": True,
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {"2026-02": True},
                "medicaid_ltss_csra": 90_000.0,
                "medicaid_ltss_individual_countable_resources": {"2026-02": 2_000.0},
                "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                    "2026-02": 88_000.0
                },
            },
            "p2": {
                "age": 85,
                "is_ssi_aged_blind_disabled": True,
                "medicaid_ltss_setting": {"2026-02": "INSTITUTIONAL"},
                "medicaid_ltss_waiver": {"2026-02": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-02": 1},
                "medicaid_ltss_has_community_spouse": {"2026-02": True},
                "medicaid_ltss_is_initial_eligibility_determination": {"2026-02": True},
                "medicaid_ltss_csra": {"2026-01": 50_000.0},
                "medicaid_ltss_individual_countable_resources": {"2026-02": 2_000.0},
                "medicaid_ltss_non_delaware_community_spouse_countable_resources": {
                    "2026-02": 48_000.0
                },
            },
        },
        "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
        "households": {
            "h1": {"members": ["p1"], "state_code": "OK"},
            "h2": {"members": ["p2"], "state_code": "OK"},
        },
    }
    for ref_s in (None, _CsraR53NoFormula):
        sim_r56_sc = _batch6_sim(
            reform=ref_s, situation=sit_r56_scalar, default_input_period=YEAR
        )
        assert float(
            sim_r56_sc.calculate("medicaid_ltss_csra", "2026-02")[0]
        ) == pytest.approx(90_000.0, abs=0.01)
        assert bool(
            sim_r56_sc.calculate("medicaid_ltss_csra_resource_eligible", "2026-02")[0]
        )
        del sim_r56_sc
        gc.collect()

    # R57 P1 #3a: Multi-person runtime set_input("current_pregnancy_month", "2026-07", [9, 0])
    # clears the second KY applicant even when an initial July input existed.
    sim_r57_preg2 = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "current_pregnancy_month": {"2026-07": 9},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
                "p2": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    sim_r57_preg2.set_input("current_pregnancy_month", "2026-07", [9, 0])
    assert list(
        sim_r57_preg2.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED"]
    del sim_r57_preg2

    # R57 P1 #3b: Unrelated earnings axis must NOT disqualify OK applicant turning 65.
    sim_r57_ax_age = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 64},
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
                "p2": {
                    "age": {YEAR: 64},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "period": YEAR,
                        "index": 0,
                        "min": 0,
                        "max": 1_000,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r57_ax_age.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_r57_ax_age

    # R57 P2 #1: Resolved CSRA get_array cache must be simulation-local (no cross-clone leak).
    sim_r57_orig = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-01": 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    sim_r57_clone = sim_r57_orig.clone()
    sim_r57_orig.set_input("medicaid_ltss_csra", "2026-01", [0.0, 200.0])
    sim_r57_clone.set_input("medicaid_ltss_csra", "2026-01", [0.0, 300.0])
    assert list(
        sim_r57_orig.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 200.0], abs=0.01)
    assert list(
        sim_r57_clone.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    assert list(
        sim_r57_orig.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 200.0], abs=0.01)
    assert list(
        sim_r57_clone.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    del sim_r57_orig, sim_r57_clone

    # R58 P1 #1: Annual CSRA axis must NOT overwrite a narrower fixed February
    # award on the same person, and two parallel CSRA axes (annual vs 2-month)
    # on the same person must be order-independent (narrower 2-month wins Feb).
    sim_r58_fix_ax = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-02": 50_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "2026",
                        "min": 80_000,
                        "max": 100_000,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r58_fix_ax.calculate("medicaid_ltss_csra", "2026-02")
    ) == pytest.approx([50_000.0, 50_000.0], abs=0.01)
    assert list(
        sim_r58_fix_ax.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([80_000.0, 100_000.0], abs=0.01)
    del sim_r58_fix_ax

    _ax_ann = {
        "name": "medicaid_ltss_csra",
        "period": "2026",
        "min": 80_000,
        "max": 100_000,
        "count": 2,
    }
    _ax_2m = {
        "name": "medicaid_ltss_csra",
        "period": "month:2026-01:2",
        "min": 40_000,
        "max": 60_000,
        "count": 2,
    }
    for _ax_pair in ([_ax_ann, _ax_2m], [_ax_2m, _ax_ann]):
        sim_r58_par = Simulation(
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 85},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
                "axes": [_ax_pair],
            }
        )
        assert list(
            sim_r58_par.calculate("medicaid_ltss_csra", "2026-02")
        ) == pytest.approx([40_000.0, 60_000.0], abs=0.01)
        assert list(
            sim_r58_par.calculate("medicaid_ltss_csra", "2026-03")
        ) == pytest.approx([80_000.0, 100_000.0], abs=0.01)
        del sim_r58_par

    # R58 P1 #2: Index-scoped pregnancy / ABD axes must NOT disqualify untargeted
    # applicants in the same simulation.
    sim_r58_preg_ax = Simulation(
        situation={
            "people": {
                "p_swept": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
                "p_other": {
                    "age": {YEAR: 30},
                    "is_pregnant": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_swept"]},
                "m2": {"members": ["p_other"]},
            },
            "households": {
                "h1": {"members": ["p_swept"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["p_other"], "state_code": {YEAR: "KY"}},
            },
            "axes": [
                [
                    {
                        "name": "current_pregnancy_month",
                        "period": "2026-07",
                        "index": 0,
                        "min": 0,
                        "max": 9,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r58_preg_ax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r58_preg_ax

    sim_r58_abd_ax = Simulation(
        situation={
            "people": {
                "p_turns65": {
                    "age": {YEAR: 64},
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
                "p_swept_abd": {
                    "age": {YEAR: 45},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-07": 2_000.0
                    },
                },
            },
            "marital_units": {
                "m1": {"members": ["p_turns65"]},
                "m2": {"members": ["p_swept_abd"]},
            },
            "households": {
                "h1": {"members": ["p_turns65"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p_swept_abd"], "state_code": {YEAR: "OK"}},
            },
            "axes": [
                [
                    {
                        "name": "is_ssi_aged_blind_disabled",
                        "period": "2026",
                        "index": 1,
                        "min": 0,
                        "max": 1,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r58_abd_ax.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "UNMODELED", "SPECIAL_INCOME", "SPECIAL_INCOME"]
    del sim_r58_abd_ax

    # R58 P2 #1: Warmed clone keeps isolated CSRA resolved cache (clone-only
    # writes/deletes never corrupt original), and direct holder writes on a
    # warmed original invalidate both calculate() and get_array().
    sim_r58_warm = _batch6_sim(
        reform=_CsraR53NoFormula,
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-01": 100.0},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        sim_r58_warm.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100.0], abs=0.01)
    sim_r58_wclone = sim_r58_warm.clone()
    assert list(
        sim_r58_wclone.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 100.0], abs=0.01)
    sim_r58_wclone.get_holder("medicaid_ltss_csra").set_input(
        "2026-01", np.array([0.0, 300.0], dtype=np.float32)
    )
    assert list(
        sim_r58_warm.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 100.0], abs=0.01)
    assert list(
        sim_r58_wclone.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    assert list(
        sim_r58_wclone.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 300.0], abs=0.01)
    sim_r58_warm.get_holder("medicaid_ltss_csra").set_input(
        "2026-01", np.array([0.0, 250.0], dtype=np.float32)
    )
    assert list(
        sim_r58_warm.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 250.0], abs=0.01)
    assert list(
        sim_r58_warm.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 250.0], abs=0.01)

    # Round-59 P1 #1: Fully shadowed CSRA axis preserves count without IndexError.
    sim_r59_shad = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {
                        "2026-01": 45_000.0,
                        "2026-02": 50_000.0,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "count": 2,
                        "min": 10_000.0,
                        "max": 90_000.0,
                        "period": "month:2026-01:2",
                    }
                ]
            ],
        }
    )
    assert list(
        sim_r59_shad.calculate("medicaid_ltss_csra", "2026-01")
    ) == pytest.approx([45_000.0, 45_000.0], abs=0.01)
    assert list(
        sim_r59_shad.calculate("medicaid_ltss_csra", "2026-02")
    ) == pytest.approx([50_000.0, 50_000.0], abs=0.01)
    del sim_r59_shad

    # Round-59 P2 #2 (get_array BEFORE calculate after direct Jan write),
    # P1 #2 (direct March write overrides sparse mask), P2 #1 (clone after
    # cents override never revives stale cache), and positional delete_arrays(p, bn).
    sim_r58_warm.get_holder("medicaid_ltss_csra").set_input(
        "2026-01", np.array([0.0, 275.0], dtype=np.float32)
    )
    assert list(
        sim_r58_warm.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 275.0], abs=0.01)
    assert list(
        sim_r58_warm.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 275.0], abs=0.01)
    # P2 #1: Change a formula-backed CSRA input and immediately clone -> clone's
    # first get_array and calculate must both see fresh $80,000 (not stale $100,000).
    sim_r59_f = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 85},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(sim_r59_f.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.01
    )
    sim_r59_f.set_input(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
        "2026-03",
        [-1, 16_000_000],
    )
    sim_r59_fcl = sim_r59_f.clone()
    assert list(
        sim_r59_fcl.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 80_000.0], abs=0.01)
    assert list(
        sim_r59_fcl.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 80_000.0], abs=0.01)
    del sim_r59_f, sim_r59_fcl
    sim_r59_cl = sim_r58_warm.clone()
    # P1 #2: Direct March holder write overrides sparse explicit mask -> [50000, 350] on both APIs.
    sim_r59_cl.get_holder("medicaid_ltss_csra").set_input(
        "2026-03", np.array([50_000.0, 350.0], dtype=np.float32)
    )
    assert list(sim_r59_cl.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 350.0], abs=0.01
    )
    assert list(
        sim_r59_cl.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 350.0], abs=0.01)
    # P2 #2 positional delete_arrays(period, branch_name)
    br_r59 = sim_r59_cl.get_branch("br_r59")
    br_r59.get_holder("medicaid_ltss_csra").set_input(
        "2026-03", np.array([50_000.0, 400.0], dtype=np.float32), branch_name="br_r59"
    )
    assert list(br_r59.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 400.0], abs=0.01
    )
    br_r59.get_holder("medicaid_ltss_csra").delete_arrays("2026-03", "br_r59")
    assert list(br_r59.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 350.0], abs=0.01
    )

    del sim_r56_preg_rt, sim_r58_warm, sim_r58_wclone, sim_r59_cl, br_r59

    # --- Batch 6 Round-60 regressions (2 P1 + 4 P2) ---
    # P1 #1a: Shadowed CSRA 2nd axis dimension must NOT overwrite winning 1st-dim Jan sweep.
    sim_r60_ax = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                }
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "2026-01",
                        "min": 45_000,
                        "max": 46_000,
                        "count": 2,
                    },
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "2026-02",
                        "min": 50_000,
                        "max": 51_000,
                        "count": 2,
                    },
                ],
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "month:2026-01:2",
                        "min": 60_000,
                        "max": 70_000,
                        "count": 2,
                    }
                ],
            ],
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert list(sim_r60_ax.calculate("medicaid_ltss_csra", "2026-01")) == pytest.approx(
        [45_000.0, 46_000.0, 45_000.0, 46_000.0], abs=0.01
    )
    assert list(sim_r60_ax.calculate("medicaid_ltss_csra", "2026-02")) == pytest.approx(
        [50_000.0, 51_000.0, 50_000.0, 51_000.0], abs=0.01
    )
    # P1 #1b: Shadowed CSRA axis must NOT zero a valid Core expression "45000 + 1".
    sim_r60_expr = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {
                        "2026-01": "INSTITUTIONAL",
                        "2026-02": "INSTITUTIONAL",
                    },
                    "medicaid_ltss_waiver": {"2026-01": "NONE", "2026-02": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {
                        "2026-01": 1,
                        "2026-02": 1,
                    },
                    "medicaid_ltss_has_community_spouse": {
                        "2026-01": True,
                        "2026-02": True,
                    },
                    "medicaid_ltss_csra": {
                        "2026-01": "45000 + 1",
                        "2026-02": 50_000,
                    },
                }
            },
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_csra",
                        "period": "month:2026-01:2",
                        "min": 60_000,
                        "max": 70_000,
                        "count": 2,
                    }
                ]
            ],
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert list(
        sim_r60_expr.calculate("medicaid_ltss_csra", "2026-01")
    ) == pytest.approx([45_001.0, 45_001.0], abs=0.01)
    del sim_r60_ax, sim_r60_expr

    # P1 #2: KY shared-room guard honors explicit medicaid_category=SENIOR_OR_DISABLED.
    sim_r60_ky = Simulation(
        situation={
            "people": {
                "sp1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 1_500},
                },
                "sp2": {
                    "age": {YEAR: 60},
                    "medicaid_category": {YEAR: "SENIOR_OR_DISABLED"},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 2},
                    "medicaid_ltss_reported_gross_unearned_income": {"2026-07": 1_500},
                },
            },
            "marital_units": {
                "m1": {
                    "members": ["sp1", "sp2"],
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        "2026-07": True
                    },
                    "ky_medicaid_ltss_spouses_share_same_room": {"2026-07": True},
                }
            },
            "households": {
                "h1": {"members": ["sp1", "sp2"], "state_code": {YEAR: "KY"}}
            },
        }
    )
    assert list(
        sim_r60_ky.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED"]
    del sim_r60_ky

    # P2 #1: Deleting cents snapshot override invalidates CSRA resolved cache for clones.
    sim_r60_del = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r60_del.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100_000.0], abs=0.01)
    sim_r60_del.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays("2026-03")
    cl_r60_del = sim_r60_del.clone()
    assert list(
        cl_r60_del.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([50_000.0, 80_000.0], abs=0.01)
    assert list(cl_r60_del.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 80_000.0], abs=0.01
    )
    del sim_r60_del, cl_r60_del

    # P2 #2: Ignored write to neutralized medicaid_ltss_csra must NOT create marker or bump _inputs_set.
    class _NeutCsraR60(Reform):
        def apply(self):
            self.neutralize_variable("medicaid_ltss_csra")

    sim_r60_neut = _batch6_sim(
        reform=_NeutCsraR60,
        situation={
            "people": {"p1": {"age": {YEAR: 75}}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "OK"}}},
        },
    )
    pre_ins = getattr(sim_r60_neut, "_inputs_set", 0)
    sim_r60_neut.get_holder("medicaid_ltss_csra").set_input("2026-03", [50_000.0])
    assert getattr(sim_r60_neut, "_inputs_set", 0) == pre_ins
    assert (
        sim_r60_neut.get_holder("medicaid_ltss_csra_explicit_input_marker").get_array(
            "2026-03"
        )
        is None
    )
    del sim_r60_neut

    # P2 #3: Sparse variable-map and situation loading order ([True, False] before
    # or after dollar input) preserves [50000, 100000] without overwriting marker.
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem

    tbs_r60_ord = CountryTaxBenefitSystem()
    for _ord_mode in ("marker_first", "csra_first"):
        vmap_r60 = {
            "person_id": {YEAR: np.array([0, 1])},
            "person_household_id": {YEAR: np.array([0, 1])},
            "person_marital_unit_id": {YEAR: np.array([0, 1])},
            "person_tax_unit_id": {YEAR: np.array([0, 1])},
            "person_spm_unit_id": {YEAR: np.array([0, 1])},
            "person_family_id": {YEAR: np.array([0, 1])},
            "household_id": {YEAR: np.array([0, 1])},
            "marital_unit_id": {YEAR: np.array([0, 1])},
            "tax_unit_id": {YEAR: np.array([0, 1])},
            "spm_unit_id": {YEAR: np.array([0, 1])},
            "family_id": {YEAR: np.array([0, 1])},
            "state_code": {YEAR: np.array(["OK", "OK"])},
            "age": {YEAR: np.array([75, 75])},
            "is_ssi_aged_blind_disabled": {YEAR: np.array([True, True])},
            "medicaid_ltss_setting": {
                "2026-03": np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
            },
            "medicaid_ltss_waiver": {"2026-03": np.array(["NONE", "NONE"])},
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-03": np.array([1, 1])
            },
            "medicaid_ltss_has_community_spouse": {"2026-03": np.array([True, True])},
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-03": np.array([0.0, 200_000.0])
            },
        }
        if _ord_mode == "marker_first":
            vmap_r60["medicaid_ltss_csra_explicit_input_marker"] = {
                "2026-03": np.array([True, False])
            }
            vmap_r60["medicaid_ltss_csra"] = {"2026-03": np.array([50_000.0, 0.0])}
        else:
            vmap_r60["medicaid_ltss_csra"] = {"2026-03": np.array([50_000.0, 0.0])}
            vmap_r60["medicaid_ltss_csra_explicit_input_marker"] = {
                "2026-03": np.array([True, False])
            }
        sim_vmap_r60 = SimulationBuilder().build_from_variables(tbs_r60_ord, vmap_r60)
        assert list(
            sim_vmap_r60.calculate("medicaid_ltss_csra", "2026-03")
        ) == pytest.approx([50_000.0, 100_000.0], abs=0.01)
        del sim_vmap_r60
    del tbs_r60_ord
    sim_r60_ord = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": True},
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": False},
                    "medicaid_ltss_csra": {"2026-03": 0.0},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "OK"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r60_ord.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100_000.0], abs=0.01)
    del sim_r60_ord, SimulationBuilder

    # P2 #4: Direct Holder.set_input on current_pregnancy_month & is_ssi_aged_blind_disabled
    # updates qualification masks identically to Simulation.set_input.
    sim_r60_dir = Simulation(
        situation={
            "people": {
                "ky1": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "current_pregnancy_month": {"2026-07": 0},
                },
                "ky2": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                },
                "ok1": {
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["ky1"]},
                "m2": {"members": ["ky2"]},
                "m3": {"members": ["ok1"]},
            },
            "households": {
                "h1": {"members": ["ky1", "ky2"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["ok1"], "state_code": {YEAR: "OK"}},
            },
        }
    )
    assert list(
        sim_r60_dir.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "UNMODELED", "SPECIAL_INCOME"]
    sim_r60_dir.get_holder("current_pregnancy_month").set_input(
        "2026-07", np.array([0, 8, 0], dtype=np.int32)
    )
    sim_r60_dir.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False, False], dtype=bool)
    )
    assert list(
        sim_r60_dir.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    del sim_r60_dir

    # Round-61/62 regressions (P1 + 6 P2s):
    # P1 & R62 P2 #6: KY ongoing shared-room couple with BOTH marital-unit flags
    # explicitly true: 1 ABD + 1 non-ABD pregnant with medicaid_category=MEDICALLY_NEEDY
    # returns [SPECIAL_INCOME, SPECIAL_INCOME]; both-ABD control returns [UNMODELED, UNMODELED].
    sim_r61_ky_mn = Simulation(
        situation={
            "people": {
                "s1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
                "s2": {
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "is_pregnant": {YEAR: True},
                    "medicaid_category": {YEAR: "MEDICALLY_NEEDY"},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
                "c1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
                "c2": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": False
                    },
                },
            },
            "marital_units": {
                "m0": {
                    "members": ["s1", "s2"],
                    "ky_medicaid_ltss_spouses_share_same_room": {"2026-03": True},
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        "2026-03": True
                    },
                },
                "m_ctrl": {
                    "members": ["c1", "c2"],
                    "ky_medicaid_ltss_spouses_share_same_room": {"2026-03": True},
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility": {
                        "2026-03": True
                    },
                },
            },
            "households": {
                "h0": {
                    "members": ["s1", "s2", "c1", "c2"],
                    "state_code": {YEAR: "KY"},
                }
            },
        }
    )
    assert list(
        sim_r61_ky_mn.calculate(
            "medicaid_ltss_financial_pathway", "2026-03"
        ).decode_to_str()
    ) == ["SPECIAL_INCOME", "SPECIAL_INCOME", "UNMODELED", "UNMODELED"]

    # P2 #1: Snapshot cents deletion invalidates warmed CSRA, resource, and composite screens.
    sim_r61_del = Simulation(
        situation={
            "people": {
                "p0": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 100_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 10_000_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 50_000.0
                    },
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 90_000.0
                    },
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(
        sim_r61_del.calculate("medicaid_ltss_csra", "2026-03")
    ) == pytest.approx([50_000.0, 100_000.0], abs=0.02)
    assert list(
        sim_r61_del.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")
    ) == [True, True]
    assert list(
        sim_r61_del.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-03"
        )
    ) == [True, True]
    sim_r61_del.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays("2026-03")
    cl_r61_del = sim_r61_del.clone()
    for _s_d in (sim_r61_del, cl_r61_del):
        assert list(_s_d.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
            [50_000.0, 80_000.0], abs=0.02
        )
        assert list(
            _s_d.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")
        ) == [True, False]
        assert list(
            _s_d.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-03")
        ) == [True, False]

    # P2 #2: Core-built SimulationBuilder + reused simulation variable-map load
    from policyengine_core.simulations.simulation_builder import (
        SimulationBuilder as _SB61,
    )

    _tbs61 = sim_r61_ky_mn.tax_benefit_system
    _sb61 = _SB61()
    _sb61.set_default_period("2026-07")
    _csim61 = _sb61.build_from_entities(
        _tbs61,
        {
            "people": {
                "ky1": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "current_pregnancy_month": {"2026-07": 0},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 200_000.0
                    },
                    "medicaid_ltss_csra": {"2026-07": 50_000.0},
                },
                "ky2": {
                    "age": {YEAR: 30},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-07": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-07": 200_000.0
                    },
                },
                "ok1": {
                    "monthly_age": {"2026-07": 65},
                    "medicaid_ltss_setting": {"2026-07": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-07": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-07": 1},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                },
            },
            "marital_units": {
                "m1": {"members": ["ky1"]},
                "m2": {"members": ["ky2"]},
                "m3": {"members": ["ok1"]},
            },
            "households": {
                "h1": {"members": ["ky1", "ky2"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["ok1"], "state_code": {YEAR: "OK"}},
            },
        },
    )
    assert list(
        _csim61.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()
    ) == ["UNMODELED", "UNMODELED", "SPECIAL_INCOME"]
    _csim61.get_holder("current_pregnancy_month").set_input(
        "2026-07", np.array([0, 8, 0], dtype=np.int32)
    )
    _csim61.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False, False], dtype=bool)
    )
    assert list(
        _csim61.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()
    ) == ["UNMODELED", "SPECIAL_INCOME", "UNMODELED"]
    _csim61.get_holder("medicaid_ltss_csra").set_input(
        "2026-07", np.array([50_000.0, 400.0, 0.0], dtype=np.float32)
    )
    assert list(
        _csim61.calculate("medicaid_ltss_csra", "2026-07")[:2]
    ) == pytest.approx([50_000.0, 400.0], abs=0.02)
    _rsb61 = _SB61()
    _rsim61 = _rsb61.build_from_variables(
        _tbs61,
        {
            "person_id": {YEAR: np.array([0, 1])},
            "marital_unit_id": {YEAR: np.array([0, 1])},
            "person_marital_unit_id": {YEAR: np.array([0, 1])},
            "household_id": {YEAR: np.array([0, 1])},
            "person_household_id": {YEAR: np.array([0, 1])},
            "state_code": {YEAR: np.array(["KY", "KY"])},
            "is_ssi_aged_blind_disabled": {YEAR: np.array([True, True])},
            "medicaid_ltss_setting": {
                "2026-03": np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
            },
            "medicaid_ltss_waiver": {"2026-03": np.array(["NONE", "NONE"])},
            "medicaid_ltss_has_community_spouse": {"2026-03": np.array([True, True])},
            "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                "2026-03": np.array([200_000.0, 200_000.0])
            },
            "medicaid_ltss_csra_explicit_input_marker": {
                "2026-03": np.array([True, False])
            },
            "medicaid_ltss_csra": {"2026-03": np.array([50_000.0, 0.0])},
        },
        # Reuse a simulation that already has two people and two of every
        # group, so the builder updates it at the same size. Since
        # policyengine-core#611, Core's simulation builder refuses to change
        # the number of people or groups in a simulation it is given that
        # already holds inputs.
        simulation=Simulation(
            situation={
                "people": {
                    "x": {"is_ssi_aged_blind_disabled": {YEAR: True}},
                    "y": {"is_ssi_aged_blind_disabled": {YEAR: True}},
                },
                "tax_units": {"tx": {"members": ["x"]}, "ty": {"members": ["y"]}},
                "families": {"fx": {"members": ["x"]}, "fy": {"members": ["y"]}},
                "spm_units": {"sx": {"members": ["x"]}, "sy": {"members": ["y"]}},
                "marital_units": {"mx": {"members": ["x"]}, "my": {"members": ["y"]}},
                "households": {
                    "hx": {"members": ["x"], "state_code": {YEAR: "KY"}},
                    "hy": {"members": ["y"], "state_code": {YEAR: "KY"}},
                },
            }
        ),
    )
    assert list(_rsim61.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.02
    )

    # P2 #3 & #4 & #5: scalar/annual False markers, all-False first holder read,
    # and January 1900 VA axis preserved when no CSRA sentinel was inserted.
    for _m_in in (False, {YEAR: False}):
        _sm61 = Simulation(
            situation={
                "people": {
                    "p0": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2026-03": "NONE"},
                        "medicaid_ltss_has_community_spouse": {"2026-03": True},
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-03": 200_000.0
                        },
                        "medicaid_ltss_csra": {"2026-03": 50_000.0},
                        "medicaid_ltss_csra_explicit_input_marker": (
                            True if _m_in is False else {YEAR: True}
                        ),
                    },
                    "p1": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {"2026-03": "NONE"},
                        "medicaid_ltss_has_community_spouse": {"2026-03": True},
                        "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                            "2026-03": 200_000.0
                        },
                        "medicaid_ltss_csra": {"2026-03": 0.0},
                        "medicaid_ltss_csra_explicit_input_marker": _m_in,
                    },
                },
                "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
                "households": {
                    "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                    "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
                },
            }
        )
        assert list(_sm61.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
            [50_000.0, 100_000.0], abs=0.02
        )
    _saf61 = Simulation(
        situation={
            "people": {
                "p0": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 40_000.0
                    },
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": False},
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                    "medicaid_ltss_csra": {"2026-03": 0.0},
                    "medicaid_ltss_csra_explicit_input_marker": {"2026-03": False},
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(
        _saf61.get_holder("medicaid_ltss_csra").get_array("2026-03")
    ) == pytest.approx([32_532, 100_000.0], abs=0.02)
    _sva61 = Simulation(
        situation={
            "people": {"p0": {"is_ssi_aged_blind_disabled": {YEAR: True}}},
            "marital_units": {"m0": {"members": ["p0"]}},
            "households": {"h0": {"members": ["p0"], "state_code": {YEAR: "KY"}}},
            "axes": [
                [
                    {
                        "name": "medicaid_ltss_va_aid_and_attendance_income",
                        "period": "1900-01",
                        "min": 100,
                        "max": 200,
                        "count": 2,
                    }
                ]
            ],
        }
    )
    assert list(
        _sva61.calculate("medicaid_ltss_va_aid_and_attendance_income", "1900-01")
    ) == pytest.approx([100.0, 200.0], abs=0.01)

    # Round-62 regressions (all 6 R61 P2s):
    # R62 P2 #1a: Deleting inherited snapshot cents on a warmed named branch AND
    # direct Holder.set_input snapshot cents write on default branch invalidate CSRA & eligibility.
    sim_r62_br = Simulation(
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                    "medicaid_ltss_individual_countable_resources": {
                        "2026-03": 90_000.0
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    br_r62 = sim_r62_br.get_branch("br_r62_del")
    assert float(br_r62.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        100_000.0, abs=0.02
    )
    assert bool(br_r62.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0])
    assert bool(
        br_r62.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-03")[0]
    )
    br_r62.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays("2026-03")
    assert float(br_r62.calculate("medicaid_ltss_csra", "2026-03")[0]) == pytest.approx(
        80_000.0, abs=0.02
    )
    assert not bool(
        br_r62.calculate("medicaid_ltss_csra_resource_eligible", "2026-03")[0]
    )
    assert not bool(
        br_r62.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-03")[0]
    )
    # Direct Holder.set_input on warmed default branch updates CSRA immediately.
    sim_r62_def = Simulation(
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_is_initial_eligibility_determination": {
                        "2026-03": True
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        "2026-03": 20_000_000
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert float(
        sim_r62_def.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(100_000.0, abs=0.02)
    sim_r62_def.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).set_input("2026-03", np.array([12_000_000], dtype=np.int64))
    assert float(
        sim_r62_def.calculate("medicaid_ltss_csra", "2026-03")[0]
    ) == pytest.approx(60_000.0, abs=0.02)
    del sim_r62_def

    # R62 P2 #3: CoreSimulation.build_from_dataset marks _ltss_init_done so live
    # direct Holder.set_input of [51000, 52000] overwrites old False marker.
    from pathlib import Path as _Path62
    from policyengine_core.data import Dataset as _DS62
    from policyengine_core.simulations.simulation import Simulation as _CoreSim62

    class _MiniDS62(_DS62):
        name = "mini_b6_r62"
        label = "Mini B6 R62"
        data_format = _DS62.TIME_PERIOD_ARRAYS
        time_period = 2026
        file_path = _Path62("/tmp/mini_b6_r62_unused.h5")

        def generate(self):
            pass

        def load(self, *args, **kwargs):
            return self.load_dataset()

        def load_dataset(self):
            d = {
                "person_id": {YEAR: np.array([0, 1])},
                "state_code": {YEAR: np.array(["KY", "KY"])},
                "is_ssi_aged_blind_disabled": {YEAR: np.array([True, True])},
                "medicaid_ltss_setting": {
                    "2026-03": np.array(["INSTITUTIONAL", "INSTITUTIONAL"])
                },
                "medicaid_ltss_waiver": {"2026-03": np.array(["NONE", "NONE"])},
                "medicaid_ltss_has_community_spouse": {
                    "2026-03": np.array([True, True])
                },
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                    "2026-03": np.array([200_000.0, 200_000.0])
                },
                "medicaid_ltss_csra_explicit_input_marker": {
                    "2026-03": np.array([True, False])
                },
                "medicaid_ltss_csra": {"2026-03": np.array([50_000.0, 0.0])},
            }
            for _ge in _tbs61.group_entities:
                d[f"{_ge.key}_id"] = {YEAR: np.array([0, 1])}
                d[f"person_{_ge.key}_id"] = {YEAR: np.array([0, 1])}
            return d

    _ds_sim62 = _CoreSim62(tax_benefit_system=_tbs61, dataset=_MiniDS62())
    assert list(_ds_sim62.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.02
    )
    _ds_sim62.get_holder("medicaid_ltss_csra").set_input(
        "2026-03", np.array([51_000.0, 52_000.0], dtype=np.float32)
    )
    assert list(_ds_sim62.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [51_000.0, 52_000.0], abs=0.02
    )
    del _ds_sim62

    # R62 P2 #1b: Deleting a $700k home-equity override on a warmed simulation
    # invalidates medicaid_ltss_home_equity_eligible and composite when $800k fallback takes effect.
    sim_r62_he = Simulation(
        situation={
            "people": {
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-03": 1},
                    "medicaid_ltss_home_ownership_share": {"2026-03": 1.0},
                    "medicaid_ltss_home_market_value": {
                        "2026-02": 800_000.0,
                        "2026-03": 700_000.0,
                    },
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert bool(
        sim_r62_he.calculate("medicaid_ltss_home_equity_eligible", "2026-03")[0]
    )
    assert bool(
        sim_r62_he.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-03"
        )[0]
    )
    sim_r62_he.get_holder("medicaid_ltss_home_market_value").delete_arrays("2026-03")
    assert not bool(
        sim_r62_he.calculate("medicaid_ltss_home_equity_eligible", "2026-03")[0]
    )
    assert not bool(
        sim_r62_he.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-03"
        )[0]
    )

    # R62 P2 #4: Annual null marker {"2026": None} behaves like omitted marker ([50000, 100000]).
    _snull62 = Simulation(
        situation={
            "people": {
                "p0": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                    "medicaid_ltss_csra": {"2026-03": 50_000.0},
                    "medicaid_ltss_csra_explicit_input_marker": {YEAR: None},
                },
                "p1": {
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-03": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-03": "NONE"},
                    "medicaid_ltss_has_community_spouse": {"2026-03": True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        "2026-03": 200_000.0
                    },
                },
            },
            "marital_units": {"m0": {"members": ["p0"]}, "m1": {"members": ["p1"]}},
            "households": {
                "h0": {"members": ["p0"], "state_code": {YEAR: "KY"}},
                "h1": {"members": ["p1"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    assert list(_snull62.calculate("medicaid_ltss_csra", "2026-03")) == pytest.approx(
        [50_000.0, 100_000.0], abs=0.02
    )

    # R62 P2 #5: Shadowed CSRA axis never erases genuine January 1900 VA sweep in either order.
    for _va_first in (True, False):
        _ax_va = [
            {
                "name": "medicaid_ltss_va_aid_and_attendance_income",
                "period": "1900-01",
                "min": 100,
                "max": 200,
                "count": 2,
            }
        ]
        _ax_csra = [
            {
                "name": "medicaid_ltss_csra",
                "period": YEAR,
                "min": 40_000,
                "max": 60_000,
                "count": 2,
            }
        ]
        _s1900 = Simulation(
            situation={
                "people": {
                    "p0": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_csra": {
                            f"{YEAR}-{m:02d}": 50_000.0 for m in range(1, 13)
                        },
                    }
                },
                "marital_units": {"m0": {"members": ["p0"]}},
                "households": {"h0": {"members": ["p0"], "state_code": {YEAR: "KY"}}},
                "axes": [_ax_va, _ax_csra] if _va_first else [_ax_csra, _ax_va],
            }
        )
        _va_vals = sorted(
            float(x)
            for x in _s1900.calculate(
                "medicaid_ltss_va_aid_and_attendance_income", "1900-01"
            )
        )
        assert _va_vals == pytest.approx([100.0, 100.0, 200.0, 200.0], abs=0.01)
        del _s1900

    # Round-63 P2 #1-#3: nested-branch CSRA/eligibility invalidation, direct
    # Holder write to intermediate medicaid_ltss_individual_countable_income,
    # and default_input_period="1900-01" shadowed CSRA + VA axis preservation.
    _s63_nb = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 20_000_000
                    },
                    "medicaid_ltss_community_spouse_countable_resources": {
                        PERIOD: 90_000.0
                    },
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    _p63 = _s63_nb.get_branch("parent_r63")
    assert float(_p63.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        100_000.0
    )
    assert bool(_p63.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    assert bool(
        _p63.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _c63 = _p63.get_branch("child_r63")
    _c63.get_holder(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents"
    ).delete_arrays(PERIOD, branch_name="default")
    assert float(_c63.calculate("medicaid_ltss_csra", PERIOD)[0]) == pytest.approx(
        80_000.0
    )
    assert not bool(_c63.calculate("medicaid_ltss_csra_resource_eligible", PERIOD)[0])
    assert not bool(
        _c63.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _c63, _p63, _s63_nb

    _s63_hi = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m1": {"members": ["p1"]}},
            "households": {"h1": {"members": ["p1"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert float(
        _s63_hi.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(0.0)
    assert bool(_s63_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    _s63_hi.get_holder("medicaid_ltss_individual_countable_income").set_input(
        PERIOD, [5_000.0]
    )
    assert float(
        _s63_hi.calculate("medicaid_ltss_countable_income", PERIOD)[0]
    ) == pytest.approx(5_000.0)
    assert not bool(_s63_hi.calculate("is_medicaid_ltss_income_eligible", PERIOD)[0])
    assert not bool(
        _s63_hi.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s63_hi

    for _va_first_63 in (True, False):
        _ax_va63 = [
            {
                "name": "medicaid_ltss_va_aid_and_attendance_income",
                "min": 100.0,
                "max": 200.0,
                "count": 2,
            }
        ]
        _ax_csra63 = [
            {
                "name": "medicaid_ltss_csra",
                "min": 40_000.0,
                "max": 50_000.0,
                "count": 2,
                "period": YEAR,
            }
        ]
        _s63_def = Simulation(
            situation={
                "people": {
                    "p0": {
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_csra": {
                            f"{YEAR}-{m:02d}": 50_000.0 for m in range(1, 13)
                        },
                    }
                },
                "marital_units": {"m0": {"members": ["p0"]}},
                "households": {"h0": {"members": ["p0"], "state_code": {YEAR: "KY"}}},
                "axes": (
                    [_ax_va63, _ax_csra63] if _va_first_63 else [_ax_csra63, _ax_va63]
                ),
            },
            default_input_period="1900-01",
        )
        _va_exp63 = (
            [100.0, 200.0, 100.0, 200.0]
            if _va_first_63
            else [100.0, 100.0, 200.0, 200.0]
        )
        assert [
            float(x)
            for x in _s63_def.calculate(
                "medicaid_ltss_va_aid_and_attendance_income", "1900-01"
            )
        ] == pytest.approx(_va_exp63, abs=0.01)
        del _s63_def

    # Batch 6 R64 P1 #1: Holder invalidation never rewrites disk-backed inputs or
    # mutates parent branch exports when child_br deletes an input.
    class _DiskMock64:
        def __init__(self):
            self._data = {}
            self._derived = {}
            self._files = {}

        def put(
            self,
            value,
            period,
            branch_name="default",
            derived=False,
            sequence_number=None,
        ):
            self._data[(branch_name, period)] = value.copy()
            self._derived[(branch_name, period)] = bool(derived)
            self._files[f"{branch_name}_{period}"] = True

        def get(self, period, branch_name="default"):
            return self._data.get((branch_name, period))

        def has(self, period, branch_name="default"):
            return (branch_name, period) in self._data

        def is_derived(self, period, branch_name="default"):
            return self._derived.get((branch_name, period), False)

        def get_known_periods(self, branch_name="default"):
            return [k[1] for k in self._data.keys() if k[0] == branch_name]

        def get_known_branch_periods(self):
            return list(self._data.keys())

        def _forget_dropped_keys(self):
            pass

    _s64_disk = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 123.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    _hu64 = _s64_disk.get_holder("medicaid_ltss_reported_gross_unearned_income")
    _hu64._disk_storage = _DiskMock64()
    _hu64._disk_storage.put(
        np.array([123.0], dtype=np.float32),
        pe_period(PERIOD),
        "default",
        derived=False,
    )
    _hu64._user_input_storage = {("default", PERIOD): (pe_period(PERIOD), {"disk"})}
    _hu64._memory_storage.put(
        np.array([999.0], dtype=np.float32),
        pe_period(PERIOD),
        "default",
        derived=False,
    )
    _hu64.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_period(YEAR), derived=True
    )
    _s64_disk.get_holder("medicaid_ltss_countable_resources").set_input(
        PERIOD, np.array([1_500.0], dtype=np.float32)
    )
    assert (
        float(
            _s64_disk.to_input_dict()["medicaid_ltss_reported_gross_unearned_income"][
                PERIOD
            ][0]
        )
        == 123.0
    )
    del _s64_disk

    _s64_br = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 123.0},
                    "medicaid_ltss_countable_resources": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    _hub64 = _s64_br.get_holder("medicaid_ltss_reported_gross_unearned_income")
    _hub64._memory_storage.put(
        np.array([999.0], dtype=np.float32),
        pe_period("2026-06"),
        "default",
        derived=False,
    )
    _hub64.put_in_cache(
        np.array([1476.0], dtype=np.float32), pe_period(YEAR), derived=True
    )
    _ch64 = _s64_br.get_branch("child_br")
    _ch64.get_holder("medicaid_ltss_countable_resources").set_input(
        PERIOD, np.array([1_600.0], dtype=np.float32), branch_name="child_br"
    )
    _ch64.get_holder("medicaid_ltss_countable_resources").delete_arrays(
        PERIOD, branch_name="child_br"
    )
    assert (
        "2026-06"
        not in _s64_br.to_input_dict()["medicaid_ltss_reported_gross_unearned_income"]
    )
    del _ch64, _s64_br

    # Batch 6 R65 P2 #1: Nested child delete_arrays preserves parent's stored Holder.get_array() result.
    _s65_p = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 70},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_has_community_spouse": {PERIOD: True},
                    "medicaid_ltss_countable_resources": {PERIOD: 90_000.0},
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization": {
                        PERIOD: 160_000.0
                    },
                    "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents": {
                        PERIOD: 20_000_000
                    },
                }
            },
            "marital_units": {"m": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {YEAR: "OK"}}},
        }
    )
    assert bool(
        _s65_p.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _ch65_p = _s65_p.get_branch("child_r65")
    _ch65_p.delete_arrays(
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents",
        PERIOD,
    )
    _p_cached_arr = _s65_p.get_holder(
        "is_medicaid_ltss_financial_threshold_eligible"
    ).get_array(PERIOD)
    assert _p_cached_arr is not None and bool(_p_cached_arr[0]) is True
    assert not bool(
        _ch65_p.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _ch65_p, _s65_p

    # Batch 6 R65 P1 #1: Repeated July LTCI updates carry into synthesized August month (never freeze at first update).
    _s65_co = Simulation(
        situation={
            "people": {
                "a": {
                    "age": {YEAR: 70},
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
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0
                    },
                },
                "b": {
                    "age": {YEAR: 70},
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
                        "2026-07": 3_500.0,
                        "2026-08": 3_500.0,
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-07": 1_000.0,
                        "2026-08": 1_000.0,
                    },
                },
            },
            "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
            "households": {
                "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
                "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
            },
        }
    )
    _s65_co.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [2_000.0, 2_000.0]
    )
    assert bool(_s65_co.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    _s65_co.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [100.0, 100.0]
    )
    assert float(
        _s65_co.calculate("medicaid_ltss_countable_income", "2026-08")[0]
    ) == pytest.approx(3_400.0, abs=0.01)
    assert not bool(_s65_co.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del _s65_co

    # Batch 6 R64/R65 P2 #2: Annual CSRA axis fully shadowed by all 12 fixed months
    # exercises sentinel selection and preserves fixed scalar & "1900-1" VA $137.
    _all_12_csra = {f"2026-{m:02d}": 50_000.0 for m in range(1, 13)}
    for _va64 in (137.0, {"1900-1": 137.0}):
        _s64_va = Simulation(
            default_input_period="1900-01",
            situation={
                "people": {
                    "p": {
                        "age": {YEAR: 70},
                        "is_ssi_aged_blind_disabled": {YEAR: True},
                        "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                        "medicaid_ltss_waiver": {PERIOD: "NONE"},
                        "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                        "medicaid_ltss_csra": _all_12_csra,
                        "medicaid_ltss_va_aid_and_attendance_income": _va64,
                    }
                },
                "marital_units": {"m": {"members": ["p"]}},
                "households": {"h": {"members": ["p"], "state_code": {YEAR: "OK"}}},
                "axes": [
                    [
                        {
                            "name": "medicaid_ltss_csra",
                            "period": YEAR,
                            "min": 10_000,
                            "max": 20_000,
                            "count": 2,
                        }
                    ]
                ],
            },
        )
        np.testing.assert_allclose(
            _s64_va.calculate("medicaid_ltss_csra", PERIOD), [50_000.0, 50_000.0]
        )
        np.testing.assert_allclose(
            _s64_va.calculate("medicaid_ltss_va_aid_and_attendance_income", "1900-01"),
            [137.0, 137.0],
        )
        del _s64_va

    # Batch 6 R64 P2 #3 & #4: Direct Holder.set_input updates KY sparse separation marker
    # AND invalidates KY eligibility when monthly_age changes 20 -> 21.
    _s64_ky = Simulation(
        situation={
            "people": {
                "m1": {
                    "age": {YEAR: 15},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: True
                    },
                },
                "m2": {
                    "age": {YEAR: 15},
                    "is_ssi_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                },
            },
            "marital_units": {"mu1": {"members": ["m1"]}, "mu2": {"members": ["m2"]}},
            "households": {
                "h1": {"members": ["m1"], "state_code": {YEAR: "KY"}},
                "h2": {"members": ["m2"], "state_code": {YEAR: "KY"}},
            },
        }
    )
    _s64_ky.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    _s64_ky.get_holder(
        "ky_medicaid_ltss_is_month_of_separation_from_parents"
    ).set_input(PERIOD, np.array([False, False], dtype=bool))
    assert list(
        _s64_ky.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [
        True,
        True,
    ]
    del _s64_ky

    _s64_ma = Simulation(
        situation={
            "people": {
                "p": {
                    "monthly_age": {PERIOD: 20},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "ky_medicaid_ltss_is_month_of_separation_from_parents": {
                        PERIOD: False
                    },
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        _s64_ma.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s64_ma.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s64_ma.get_holder("monthly_age").set_input(
        PERIOD, np.array([21.0], dtype=np.float32)
    )
    assert (
        _s64_ma.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        _s64_ma.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s64_ma

    # Batch 6 R66 P1 #1: Direct Holder.set_input & Holder.delete_arrays on July LTCI refresh August.
    _sit66_co = {
        "people": {
            "a": {
                "age": {YEAR: 70},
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
                    "2026-07": 3_500.0,
                    "2026-08": 3_500.0,
                },
                "medicaid_ltss_long_term_care_insurance_income": {"2026-07": 1_000.0},
            },
            "b": {
                "age": {YEAR: 70},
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
                    "2026-07": 3_500.0,
                    "2026-08": 3_500.0,
                },
                "medicaid_ltss_long_term_care_insurance_income": {
                    "2026-07": 1_000.0,
                    "2026-08": 1_000.0,
                },
            },
        },
        "marital_units": {"m1": {"members": ["a"]}, "m2": {"members": ["b"]}},
        "households": {
            "h1": {"members": ["a"], "state_code": {YEAR: "CO"}},
            "h2": {"members": ["b"], "state_code": {YEAR: "CO"}},
        },
    }
    _s66_hset = Simulation(situation=_sit66_co)
    _s66_hset.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [2_000.0, 2_000.0]
    )
    assert bool(_s66_hset.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    _s66_hset.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        "2026-07", [100.0, 100.0]
    )
    assert float(
        _s66_hset.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            0
        ]
    ) == pytest.approx(100.0, abs=0.01)
    assert float(
        _s66_hset.calculate("medicaid_ltss_countable_income", "2026-08")[0]
    ) == pytest.approx(3_400.0, abs=0.01)
    assert not bool(
        _s66_hset.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )
    del _s66_hset

    _s66_hdel = Simulation(situation=_sit66_co)
    _s66_hdel.set_input(
        "medicaid_ltss_long_term_care_insurance_income", "2026-07", [2_000.0, 2_000.0]
    )
    assert bool(_s66_hdel.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    _s66_hdel.get_holder("medicaid_ltss_long_term_care_insurance_income").delete_arrays(
        "2026-07"
    )
    assert float(
        _s66_hdel.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")[
            0
        ]
    ) == pytest.approx(0.0, abs=0.01)
    assert not bool(
        _s66_hdel.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0]
    )
    del _s66_hdel

    # Batch 6 R66 P1 #2: KY caretaker rejects adult 27yo offspring in separate tax unit.
    _s66_ky_ad = Simulation(
        situation={
            "people": {
                "parent": {
                    "age": {YEAR: 50},
                    "own_children_in_household": {YEAR: 1},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_500.0},
                },
                "adult_child": {"age": {YEAR: 27}},
            },
            "tax_units": {
                "t1": {"members": ["parent"]},
                "t2": {"members": ["adult_child"]},
            },
            "marital_units": {
                "m1": {"members": ["parent"]},
                "m2": {"members": ["adult_child"]},
            },
            "households": {
                "h": {"members": ["parent", "adult_child"], "state_code": {YEAR: "KY"}}
            },
        }
    )
    assert (
        _s66_ky_ad.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        _s66_ky_ad.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s66_ky_ad

    # Batch 6 R66 P2 #1: Direct Holder.set_input on annual age=21 invalidates monthly_age & KY eligibility.
    _s66_age = Simulation(
        situation={
            "people": {
                "y": {
                    "age": {YEAR: 20},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_reported_gross_unearned_income": {PERIOD: 2_000.0},
                    "medicaid_ltss_individual_countable_resources": {PERIOD: 1_500.0},
                }
            },
            "marital_units": {"m": {"members": ["y"]}},
            "households": {"h": {"members": ["y"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert (
        _s66_age.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s66_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s66_age.get_holder("age").set_input(YEAR, [21])
    assert float(_s66_age.calculate("monthly_age", PERIOD)[0]) == pytest.approx(
        21.0, abs=0.01
    )
    assert (
        _s66_age.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[0]
        == "UNMODELED"
    )
    assert not bool(
        _s66_age.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s66_age

    # Batch 6 R67 regressions (P1 #1 build_from_variables explicit Aug LTCI,
    # P1 #2 KY nonresident parent_1_id & 8yo non-tax-dependent, P2 #1 direct
    # Holder.set_input age 64<->65, P2 #2/#3 COW merge/scale/reform parity).
    from policyengine_core.parameters import Parameter, ParameterNode
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_core.variables import Variable

    def _make_bv_r67():
        return SimulationBuilder().build_from_variables(
            system,
            {
                "state_code": {YEAR: ["CO"]},
                "age": {YEAR: [75]},
                "is_ssi_aged_blind_disabled": {YEAR: [True]},
                "medicaid_ltss_setting": {
                    "2026-07": ["INSTITUTIONAL"],
                    "2026-08": ["INSTITUTIONAL"],
                },
                "medicaid_ltss_waiver": {"2026-07": ["NONE"], "2026-08": ["NONE"]},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": [1],
                    "2026-08": [1],
                },
                "medicaid_ltss_long_term_care_insurance_income": {
                    "2026-07": [2_000.0],
                    "2026-08": [1_000.0],
                },
            },
        )

    _s67_bv1 = _make_bv_r67()
    _s67_bv1.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        "2026-07", np.array([100.0])
    )
    assert (
        float(
            _s67_bv1.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2026-08"
            )[0]
        )
        == 1_000.0
    )
    _s67_bv2 = _make_bv_r67()
    _s67_bv2.get_holder("medicaid_ltss_long_term_care_insurance_income").delete_arrays(
        "2026-07"
    )
    assert (
        float(
            _s67_bv2.calculate(
                "medicaid_ltss_long_term_care_insurance_income", "2026-08"
            )[0]
        )
        == 1_000.0
    )
    del _s67_bv1, _s67_bv2

    # Round-68 P1 #1: Flat builder must preserve caller-supplied LTCI marker
    # mask [True, False] rather than overwriting it with [True, True].
    _s68_bv_mk = SimulationBuilder().build_from_variables(
        system,
        {
            "state_code": {YEAR: ["CO", "CO"]},
            "age": {YEAR: [75, 75]},
            "is_ssi_aged_blind_disabled": {YEAR: [True, True]},
            "medicaid_ltss_setting": {
                "2026-07": ["INSTITUTIONAL", "INSTITUTIONAL"],
                "2026-08": ["INSTITUTIONAL", "INSTITUTIONAL"],
            },
            "medicaid_ltss_waiver": {
                "2026-07": ["NONE", "NONE"],
                "2026-08": ["NONE", "NONE"],
            },
            "medicaid_ltss_non_delaware_assistance_unit_size": {
                "2026-07": [1, 1],
                "2026-08": [1, 1],
            },
            "medicaid_ltss_long_term_care_insurance_income": {
                "2026-07": [2_000.0, 200.0],
                "2026-08": [1_000.0, 200.0],
            },
            "medicaid_ltss_ltci_explicit_input_marker": {
                "2026-08": [True, False],
            },
        },
    )
    _s68_bv_mk.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        "2026-07", np.array([100.0, 50.0])
    )
    assert list(
        _s68_bv_mk.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")
    ) == pytest.approx([1_000.0, 50.0], abs=0.01)
    del _s68_bv_mk

    # Round-68 P2 #3: Deleting a warmed age=65 input resets KY eligibility to UNMODELED / False.
    _s67_age65 = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {YEAR: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    assert not bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").set_input(YEAR, np.array([65]))
    assert bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").delete_arrays(YEAR)
    assert (
        _s67_age65.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").set_input(YEAR, np.array([65]))
    assert bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s67_age65.get_holder("age").set_input(YEAR, np.array([64]))
    assert not bool(
        _s67_age65.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    # Round-69 P2 #3: Nested branch (root -> mid -> leaf) warming SSI ABD at 65
    # in mid then deleting inherited age in leaf must evict mid's branch key in
    # leaf without touching mid (recalculating age=40 from birth_year=1986).
    _s69_root = Simulation(
        situation={
            "people": {
                "p": {
                    "birth_year": {YEAR: 1986},
                    "age": {YEAR: 64},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000.0},
                }
            },
            "marital_units": {"m": {"members": ["p"]}},
            "households": {"h": {"members": ["p"], "state_code": {YEAR: "KY"}}},
        }
    )
    _s69_mid = _s69_root.get_branch("r69_mid")
    _s69_mid.get_holder("age").set_input(YEAR, np.array([65]))
    assert bool(_s69_mid.calculate("is_ssi_aged_blind_disabled", PERIOD)[0])
    assert bool(
        _s69_mid.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    _s69_leaf = _s69_mid.get_branch("r69_leaf")
    _s69_leaf.get_holder("age").delete_arrays(YEAR)
    assert float(_s69_leaf.calculate("age", YEAR)[0]) == pytest.approx(40.0, abs=0.01)
    assert not bool(_s69_leaf.calculate("is_ssi_aged_blind_disabled", PERIOD)[0])
    assert (
        _s69_leaf.calculate("medicaid_ltss_financial_pathway", PERIOD).decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert not bool(
        _s69_leaf.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    assert bool(
        _s69_mid.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[0]
    )
    del _s69_leaf, _s69_mid, _s69_root, _s67_age65

    from policyengine_core.parameters import ParameterScale as _PeScale68

    # Batch 6 Round-70 regressions (all Round-69 P1/P2 dynamic findings):
    # (1) P1 #1: Flat builder preserves annual 2026 LTCI marker mask [True, False]
    #     instead of shadowing with synthesized all-True monthly masks.
    from policyengine_core.simulations.simulation_builder import (
        SimulationBuilder as _Sb70,
    )

    _s70_ltci = _Sb70().build_from_variables(
        system,
        {
            "age": {YEAR: np.array([70, 70])},
            "state_code": {YEAR: np.array(["AR", "AR"])},
            "household_id": {YEAR: np.array([1, 2])},
            "family_id": {YEAR: np.array([1, 2])},
            "tax_unit_id": {YEAR: np.array([1, 2])},
            "spm_unit_id": {YEAR: np.array([1, 2])},
            "marital_unit_id": {YEAR: np.array([1, 2])},
            "person_household_id": {YEAR: np.array([1, 2])},
            "person_family_id": {YEAR: np.array([1, 2])},
            "person_tax_unit_id": {YEAR: np.array([1, 2])},
            "person_spm_unit_id": {YEAR: np.array([1, 2])},
            "person_marital_unit_id": {YEAR: np.array([1, 2])},
            "medicaid_ltss_ltci_explicit_input_marker": {YEAR: np.array([True, False])},
            "medicaid_ltss_long_term_care_insurance_income": {
                PERIOD: np.array([10.0, 20.0]),
                "2026-08": np.array([1_000.0, 200.0]),
            },
        },
    )
    _s70_ltci.get_holder("medicaid_ltss_long_term_care_insurance_income").set_input(
        PERIOD, np.array([100.0, 50.0])
    )
    _aug70_ltci = _s70_ltci.calculate(
        "medicaid_ltss_long_term_care_insurance_income", "2026-08"
    )
    assert list(np.asarray(_aug70_ltci, dtype=float)) == pytest.approx(
        [1_000.0, 50.0], abs=0.01
    )
    del _s70_ltci

    # (2) P2 #1: Direct Holder.set_input on is_in_foster_care invalidates warmed KY result.
    _s70_foster = Simulation(
        situation={
            "people": {
                "p": {
                    "person_id": {YEAR: 401},
                    "age": {YEAR: 50},
                    "own_children_in_household": {YEAR: 1},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
                "a27": {"person_id": {YEAR: 402}, "age": {YEAR: 27}},
                "c8": {"person_id": {YEAR: 403}, "age": {YEAR: 8}},
            },
            "tax_units": {
                "t1": {"members": ["p"]},
                "t2": {"members": ["a27"]},
                "t3": {"members": ["c8"]},
            },
            "marital_units": {
                "m1": {"members": ["p"]},
                "m2": {"members": ["a27"]},
                "m3": {"members": ["c8"]},
            },
            "households": {
                "h": {"members": ["p", "a27", "c8"], "state_code": {YEAR: "KY"}}
            },
        }
    )
    assert (
        str(
            _s70_foster.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s70_foster.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
            0
        ]
    )
    _s70_foster.get_holder("is_in_foster_care").set_input(
        PERIOD, np.array([False, False, True])
    )
    assert (
        str(
            _s70_foster.calculate(
                "medicaid_ltss_financial_pathway", PERIOD
            ).decode_to_str()[0]
        )
        == "UNMODELED"
    )
    assert not bool(
        _s70_foster.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)[
            0
        ]
    )
    del _s70_foster

    # (3) P2 #2: Deleting a named-branch ABD override via Holder.delete_arrays
    #     discards _ltss_set_inputs for that branch and restores sparse [False, True].
    _s70_abd = Simulation(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "is_ssi_aged_blind_disabled": {YEAR: False},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
                "p2": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {
                "m1": {"members": ["p1"]},
                "m2": {"members": ["p2"]},
            },
            "tax_units": {
                "t1": {"members": ["p1"]},
                "t2": {"members": ["p2"]},
            },
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    assert list(
        _s70_abd.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, True]
    _br70 = _s70_abd.get_branch("r70_abd_br")
    _br70.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False]), branch_name="r70_abd_br"
    )
    assert list(
        _br70.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, False]
    _br70.get_holder("is_ssi_aged_blind_disabled").delete_arrays(
        YEAR, branch_name="r70_abd_br"
    )
    assert list(
        _br70.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, True]
    del _br70, _s70_abd

    # Batch 6 Round-71 regressions covering all 5 Round-70 findings (1 P1 / 4 P2):
    # (1) P1 & P2 #2: Genuine flat-input covering two-month LTCI marker (month:2026-07:2)
    #     preserves raw span without preprocessing expansion: Simulation.set_input of July
    #     [100, 50] preserves explicit August [1000, 50], AND Arkansas $3,500 gross drops
    #     to $2,500 countable income and passes the income screen.
    from policyengine_core.simulations import SimulationBuilder as _Sb72

    _s72_ltci = _Sb72().build_from_dict(
        system,
        {
            "people": {
                "p1": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                    "medicaid_ltss_long_term_care_insurance_income": {
                        "2026-08": 1_000.0
                    },
                },
                "p2": {
                    "age": {YEAR: 75},
                    "is_ssi_aged_blind_disabled": {YEAR: True},
                    "medicaid_ltss_setting": {"2026-08": "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {"2026-08": "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {"2026-08": 1},
                    "medicaid_ltss_reported_gross_unearned_income": {
                        "2026-08": 3_500.0
                    },
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        },
    )
    _mk72_h = _s72_ltci.get_holder("medicaid_ltss_ltci_explicit_input_marker")
    _mk72_h.delete_arrays()
    _mk72_h.set_input("month:2026-07:2", np.array([True, False]))
    assert any(str(kp) == "month:2026-07:2" for kp in _mk72_h.get_input_periods())
    _s72_ltci.set_input(
        "medicaid_ltss_long_term_care_insurance_income",
        "2026-07",
        np.array([100.0, 50.0]),
    )
    assert list(
        _s72_ltci.calculate("medicaid_ltss_long_term_care_insurance_income", "2026-08")
    ) == pytest.approx([1_000.0, 50.0], abs=0.01)
    assert float(
        _s72_ltci.calculate("medicaid_ltss_individual_countable_income", "2026-08")[0]
    ) == pytest.approx(2_500.0, abs=0.01)
    assert bool(_s72_ltci.calculate("is_medicaid_ltss_income_eligible", "2026-08")[0])
    del _s72_ltci

    # (2) P2 #1: Covering-period deletion ("year:2026:2") clears named-branch ABD _ltss_set_inputs entry.
    _s71_abd = _batch6_sim(
        situation={
            "people": {
                "p1": {
                    "age": {YEAR: 45},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
                "p2": {
                    "age": {YEAR: 64},
                    "monthly_age": {PERIOD: 65},
                    "medicaid_ltss_setting": {PERIOD: "INSTITUTIONAL"},
                    "medicaid_ltss_waiver": {PERIOD: "NONE"},
                    "medicaid_ltss_non_delaware_assistance_unit_size": {PERIOD: 1},
                    "medicaid_ltss_countable_income": {PERIOD: 1_000},
                },
            },
            "marital_units": {"m1": {"members": ["p1"]}, "m2": {"members": ["p2"]}},
            "tax_units": {"t1": {"members": ["p1"]}, "t2": {"members": ["p2"]}},
            "households": {
                "h1": {"members": ["p1"], "state_code": {YEAR: "AR"}},
                "h2": {"members": ["p2"], "state_code": {YEAR: "AR"}},
            },
        }
    )
    _br71 = _s71_abd.get_branch("r71_abd_br")
    _br71.get_holder("is_ssi_aged_blind_disabled").set_input(
        YEAR, np.array([False, False]), branch_name="r71_abd_br"
    )
    assert list(
        _br71.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, False]
    _br71.get_holder("is_ssi_aged_blind_disabled").delete_arrays(
        "year:2026:2", branch_name="r71_abd_br"
    )
    assert list(
        _br71.calculate("is_medicaid_ltss_financial_threshold_eligible", PERIOD)
    ) == [False, True]
    del _br71, _s71_abd

    del (
        sim_r61_ky_mn,
        sim_r61_del,
        cl_r61_del,
        _csim61,
        _rsim61,
        _saf61,
        _sva61,
        br_r62,
        sim_r62_br,
        sim_r62_he,
        _snull62,
    )
    gc.collect()


def test_batch6_caretaker_abolition():
    # (3) P2 #2 & #3: Direct Holder.set_input on is_child_of_medicaid_caretaker refreshes warmed KY eligibility,
    #     The yearly caretaker flag stays active in August because it was active January 1.
    _sit_ky_r71 = {
        "people": {
            "parent": {
                "age": {YEAR: 35},
                "medicaid_ltss_setting": {
                    "2026-07": "INSTITUTIONAL",
                    "2026-08": "INSTITUTIONAL",
                },
                "medicaid_ltss_waiver": {"2026-07": "NONE", "2026-08": "NONE"},
                "medicaid_ltss_non_delaware_assistance_unit_size": {
                    "2026-07": 1,
                    "2026-08": 1,
                },
                "medicaid_ltss_countable_income": {"2026-07": 1_000, "2026-08": 1_000},
            },
            "child": {"age": {YEAR: 10}},
        },
        "families": {"f": {"members": ["parent", "child"]}},
        "marital_units": {"m": {"members": ["parent"]}},
        "tax_units": {"t": {"members": ["parent", "child"]}},
        "spm_units": {"s": {"members": ["parent", "child"]}},
        "households": {
            "h": {"members": ["parent", "child"], "state_code": {YEAR: "KY"}}
        },
    }
    _s71_cm = _batch6_sim(situation=_sit_ky_r71)
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    _s71_cm.get_holder("is_child_of_medicaid_caretaker").set_input(
        YEAR, np.array([False, False])
    )
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    assert (
        _s71_cm.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "UNMODELED"
    )
    del _s71_cm

    from policyengine_core.periods import instant as _inst71

    class _KyAugCaretakerAbolR71(Reform):
        def apply(self):
            def _mod(parameters):
                parameters.gov.abolitions.is_child_of_medicaid_caretaker.update(
                    start=_inst71("2026-08-01"), value=True
                )
                return parameters

            self.modify_parameters(_mod)

    _s71_ab = _batch6_sim(reform=_KyAugCaretakerAbolR71, situation=_sit_ky_r71)
    assert (
        _s71_ab.calculate("medicaid_ltss_financial_pathway", "2026-07").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s71_ab.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-07")[0]
    )
    assert _s71_ab.calculate("is_child_of_medicaid_caretaker", "2026-08")[1]
    assert (
        _s71_ab.calculate("medicaid_ltss_financial_pathway", "2026-08").decode_to_str()[
            0
        ]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s71_ab.calculate("is_medicaid_ltss_financial_threshold_eligible", "2026-08")[0]
    )
    del _s71_ab

    # The same January 1 rule applies to an explicit annual caretaker flag.
    import copy as _cp72

    _sit_ky_r72_exp = _cp72.deepcopy(_sit_ky_r71)
    _sit_ky_r72_exp["people"]["child"]["is_child_of_medicaid_caretaker"] = {YEAR: True}
    _s72_ab_exp = _batch6_sim(reform=_KyAugCaretakerAbolR71, situation=_sit_ky_r72_exp)
    assert (
        _s72_ab_exp.calculate(
            "medicaid_ltss_financial_pathway", "2026-07"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s72_ab_exp.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-07"
        )[0]
    )
    assert (
        _s72_ab_exp.calculate(
            "medicaid_ltss_financial_pathway", "2026-08"
        ).decode_to_str()[0]
        == "SPECIAL_INCOME"
    )
    assert bool(
        _s72_ab_exp.calculate(
            "is_medicaid_ltss_financial_threshold_eligible", "2026-08"
        )[0]
    )
    del _s72_ab_exp
