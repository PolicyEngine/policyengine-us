"""Check Oregon kicker inputs and cache behavior on a branch."""

import pytest

from policyengine_us import Simulation


def _simulation_with_prior_tax(reported):
    first_tax = {"2025": 3_000}
    if reported is not None:
        first_tax["2024"] = reported
    return Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {"members": ["a"], "or_income_tax_before_credits": first_tax},
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )


@pytest.mark.parametrize(
    ("reported", "replacement", "original", "updated"),
    [
        pytest.param(None, [2_000, 0], [295.89, 295.89], [197.26, 0], id="add"),
        pytest.param(2_000, [1_000, 0], [197.26, 295.89], [98.63, 0], id="replace"),
    ],
)
def test_cached_kicker_uses_new_prior_year_tax(
    reported, replacement, original, updated
):
    simulation = _simulation_with_prior_tax(reported)
    branch = simulation.get_branch("kicker")
    assert branch.calculate("or_kicker", 2025) == pytest.approx(original)
    branch.set_input("or_income_tax_before_credits", 2024, replacement)
    assert branch.calculate("or_kicker", 2025) == pytest.approx(updated)
    assert simulation.calculate("or_kicker", 2025) == pytest.approx(original)


def test_delete_sparse_prior_year_tax_on_fresh_branch():
    simulation = _simulation_with_prior_tax(2_000)
    branch = simulation.get_branch("delete_tax")
    branch.delete_arrays("or_income_tax_before_credits", 2024)
    # Both units use 3,000 × 9.863% after the branch deletes the 2024 report.
    assert branch.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])
    # The parent retains A's report: 2,000 × 9.863%.
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])


def test_add_and_delete_prior_year_other_state_credit():
    simulation = _simulation_with_prior_tax(2_000)
    branch = simulation.get_branch("change_credit")
    assert branch.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])
    credit = "or_credit_for_taxes_paid_to_another_state"
    branch.set_input(credit, 2024, [315, 0])
    # A: (2,000 − 315) × 9.863% = 166.19155. B stays on the proxy.
    assert branch.calculate("or_kicker", 2025) == pytest.approx([166.19155, 295.89])
    branch.delete_arrays(credit, 2024)
    # Core deletes the input and keeps values already calculated from it.
    branch.drop_computed_arrays()
    assert branch.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])


def test_sole_tax_unit_without_members_keeps_filer():
    simulation = Simulation(
        situation={
            "people": {"a": {}},
            "households": {"h": {"members": ["a"], "state_code": {"2025": "OR"}}},
            "tax_units": {
                "tu": {
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                }
            },
        }
    )
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([197.26])


def test_inferred_tax_units_preserve_person_order_and_id_collisions():
    simulation = Simulation(
        situation={
            "people": {"tu": {}, "b": {}, "c": {}},
            "households": {
                "h1": {"members": ["tu"], "state_code": {"2025": "OR"}},
                "h2": {"members": ["b"], "state_code": {"2025": "OR"}},
                "h3": {"members": ["c"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "tu": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                },
            },
            "axes": [
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "2024",
                        "min": 1_000,
                        "max": 1_000,
                        "count": 1,
                        "index": 1,
                    }
                ]
            ],
        }
    )
    # Declared order: explicit 'tu' (member b), then unassigned 'tu' -> 'tu_' (index 1), then 'c'.
    assert list(simulation.populations["tax_unit"].ids) == ["tu0", "tu_0", "c0"]
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([197.26, 98.63, 0])


def test_sparse_direct_kicker_base_preserves_other_unit_prior_year_tax():
    simulation = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_tax_before_credits_in_prior_year": {"2025": 1_000},
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                },
            },
        }
    )
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([98.63, 197.26])


def test_delete_sparse_prior_year_tax_via_simulation_builder_and_microsimulation():
    from policyengine_core.data import Dataset
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import Microsimulation
    from policyengine_us.system import system as tbs

    situation = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
            },
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2025": 3_000},
            },
        },
    }
    builder_sim = SimulationBuilder().build_from_entities(
        tbs, tbs.preprocess_situation(situation, 2025)
    )
    assert builder_sim.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])
    builder_sim.delete_arrays("or_income_tax_before_credits", 2024)
    builder_sim.drop_computed_arrays()
    assert builder_sim.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])

    # Export sparse inputs to a Microsimulation and delete there as well.
    us_sim = Simulation(situation=situation)
    df = us_sim.to_input_dataframe()
    ids = list(range(len(df)))
    for col in (
        "person_id__2025",
        "person_household_id__2025",
        "person_tax_unit_id__2025",
        "person_family_id__2025",
        "person_spm_unit_id__2025",
        "person_marital_unit_id__2025",
    ):
        df[col] = ids
    df["state_code__2025"] = ["OR", "OR"]
    df["or_income_tax_before_credits__2025"] = [3_000.0, 3_000.0]
    msim = Microsimulation(dataset=Dataset.from_dataframe(df, 2025))
    assert msim.calculate("or_kicker", 2025).values == pytest.approx([197.26, 295.89])
    msim.delete_arrays("or_income_tax_before_credits", 2024)
    msim.drop_computed_arrays()
    assert msim.calculate("or_kicker", 2025).values == pytest.approx([295.89, 295.89])


def test_equivalent_12_month_annual_period_format_preserves_other_unit():
    simulation = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2024": 1_000, "2025": 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {
                        "month:2024-01:12": 2_000,
                        "2025": 3_000,
                    },
                },
            },
        }
    )
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([98.63, 197.26])


def test_build_from_dict_sparse_update_replaces_existing_public_tax():
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system as tbs

    sit_init = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 1_000, "2025": 3_000},
            },
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2024": 1_500, "2025": 3_000},
            },
        },
    }
    sit_upd = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {"members": ["a"], "or_income_tax_before_credits": {"2025": 3_000}},
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
            },
        },
    }
    sim = SimulationBuilder().build_from_dict(
        tbs, tbs.preprocess_situation(sit_init, 2025)
    )
    assert sim.calculate("or_kicker", 2025) == pytest.approx([98.63, 147.945])
    SimulationBuilder().build_from_dict(
        tbs, tbs.preprocess_situation(sit_upd, 2025), sim
    )
    sim.drop_computed_arrays()
    assert sim.calculate("or_kicker", 2025) == pytest.approx([295.89, 197.26])


def test_set_input_replacement_persists_through_export_and_reload():
    from policyengine_core.data import Dataset
    from policyengine_us import Microsimulation

    # Test both explicit zero replacement and non-zero replacement, plus
    # short-period selector ("2024-01-01") on a child branch.
    for selector, replacement, expected in [
        (2024, [0, 0], [0, 0]),
        (2024, [500, 750], [49.315, 73.9725]),
        ("2024-01-01", [0, 0], [0, 0]),
    ]:
        sim = _simulation_with_prior_tax(2_000)
        branch = sim.get_branch("child_export")
        branch.set_input("or_income_tax_before_credits", selector, replacement)
        assert branch.calculate("or_kicker", 2025) == pytest.approx(expected)
        # Parent remains unchanged.
        assert sim.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])
        exported = branch.to_input_dict()
        assert exported["or_reported_income_tax_before_credits"][
            "2024"
        ] == pytest.approx(replacement)
        df = branch.to_input_dataframe()
        ids = list(range(len(df)))
        for col in (
            "person_id__2025",
            "person_household_id__2025",
            "person_tax_unit_id__2025",
            "person_family_id__2025",
            "person_spm_unit_id__2025",
            "person_marital_unit_id__2025",
        ):
            if col not in df.columns:
                df[col] = ids
        df["state_code__2025"] = ["OR", "OR"]
        df["or_income_tax_before_credits__2025"] = [3_000.0, 3_000.0]
        rebuilt = Microsimulation(dataset=Dataset.from_dataframe(df, 2025))
        assert rebuilt.calculate("or_kicker", 2025).values == pytest.approx(expected)


def test_sparse_current_year_tax_preserves_other_units_calculated_proxy():
    simulation = Simulation(
        situation={
            "people": {
                "a": {"employment_income": {"2025": 40_000}},
                "b": {"employment_income": {"2025": 40_000}},
            },
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2024": 1_000, "2025": 3_000},
                },
                "b": {"members": ["b"]},
            },
        }
    )
    b_tax = simulation.calculate("or_income_tax_before_credits", 2025)[1]
    assert b_tax > 0
    assert simulation.calculate("or_kicker", 2025) == pytest.approx(
        [98.63, b_tax * 0.09863]
    )


@pytest.mark.parametrize("selector", ["2024-01-01", "2024-01", "month:2024-01:6"])
def test_january_annual_period_selectors_preserve_other_unit(selector):
    simulation = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {selector: 2_000, "2025": 3_000},
                },
            },
        }
    )
    assert simulation.calculate("or_kicker", 2025) == pytest.approx([295.89, 197.26])


def test_builder_update_invalidates_warmed_child_branch_and_handles_builder_reuse():
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system as tbs

    sit_dense = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 1_000, "2025": 3_000},
            },
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2024": 1_500, "2025": 3_000},
            },
        },
    }
    sit_sparse = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {"members": ["a"], "or_income_tax_before_credits": {"2025": 3_000}},
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
            },
        },
    }
    parent = Simulation(situation=sit_dense)
    child = parent.get_branch("warmed_child")
    assert child.calculate("or_kicker", 2025) == pytest.approx([98.63, 147.945])
    SimulationBuilder().build_from_dict(
        tbs, tbs.preprocess_situation(sit_sparse, 2025), child
    )
    # Must invalidate warmed child cache without manual drop_computed_arrays().
    assert child.calculate("or_kicker", 2025) == pytest.approx([295.89, 197.26])

    # Reusing one SimulationBuilder from sparse to dense must not replay stale hidden inputs.
    builder = SimulationBuilder()
    sit_sparse_a = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 1_000, "2025": 3_000},
            },
            "b": {"members": ["b"], "or_income_tax_before_credits": {"2025": 3_000}},
        },
    }
    sit_dense_2 = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 2_400, "2025": 3_000},
            },
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2024": 2_500, "2025": 3_000},
            },
        },
    }
    reused_sim = builder.build_from_dict(tbs, sit_sparse_a)
    assert reused_sim.calculate("or_kicker", 2025) == pytest.approx([98.63, 295.89])
    builder.build_from_dict(tbs, sit_dense_2, reused_sim)
    reused_sim.drop_computed_arrays()
    assert reused_sim.calculate("or_kicker", 2025) == pytest.approx([236.712, 246.575])


def test_invalid_axis_periods_raise_instead_of_rewriting():
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError

    for bad_period in (
        "",
        False,
        "day:2025-01-01:2",
        "month:2025-01-02:6",
        "year:2025-01-02:1",
    ):
        with pytest.raises(
            (PeriodMismatchError, SituationParsingError, ValueError, TypeError)
        ):
            Simulation(
                default_input_period=2025,
                situation={
                    "people": {"a": {}, "b": {}},
                    "households": {
                        "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                        "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                    },
                    "tax_units": {
                        "a": {
                            "members": ["a"],
                            "or_income_tax_before_credits": {"2025": 3_000},
                        },
                        "b": {
                            "members": ["b"],
                            "or_income_tax_before_credits": {"2025": 3_000},
                        },
                    },
                    "axes": [
                        [
                            {
                                "name": "or_tax_before_credits_in_prior_year",
                                "period": bad_period,
                                "min": 0,
                                "max": 1_000,
                                "count": 2,
                                "index": 0,
                            }
                        ]
                    ],
                },
            )

    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        Simulation(
            default_input_period="year:2025-01-02:1",
            situation={
                "people": {"a": {}, "b": {}},
                "households": {
                    "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                    "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                },
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                    "b": {
                        "members": ["b"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                },
                "axes": [
                    [
                        {
                            "name": "or_tax_before_credits_in_prior_year",
                            "min": 0,
                            "max": 1_000,
                            "count": 2,
                            "index": 0,
                        }
                    ]
                ],
            },
        )


def test_r4_kicker_edge_cases_mixed_multiyear_delete_negative_strings_and_rollback():
    from policyengine_core.data import Dataset
    from policyengine_core.errors import (
        PeriodMismatchError,
        ReadOnlySimulationError,
        SituationParsingError,
    )
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us import Microsimulation
    from policyengine_us.system import system as tbs

    def two_units(a_extra=None, b_extra=None):
        return {
            "people": {"a": {"age": {2025: 40}}, "b": {"age": {2025: 40}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {2025: 3_000},
                    **(a_extra or {}),
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {2025: 3_000},
                    **(b_extra or {}),
                },
            },
            "households": {
                "a": {"members": ["a"], "state_fips": {2025: 41}},
                "b": {"members": ["b"], "state_fips": {2025: 41}},
            },
        }

    def reload_both(sim):
        s_d = Simulation(situation=sim.to_input_dict())
        df = sim.to_input_dataframe()
        ids = list(range(len(df)))
        for col in (
            "person_id__2025",
            "person_household_id__2025",
            "person_tax_unit_id__2025",
            "person_family_id__2025",
            "person_spm_unit_id__2025",
            "person_marital_unit_id__2025",
            "household_id__2025",
            "tax_unit_id__2025",
            "family_id__2025",
            "spm_unit_id__2025",
            "marital_unit_id__2025",
        ):
            if col not in df.columns:
                df[col] = ids
        if "household_weight__2025" not in df.columns:
            df["household_weight__2025"] = [1.0] * len(df)
        s_df = Microsimulation(dataset=Dataset.from_dataframe(df, time_period=2025))
        return s_d, s_df

    # Mixed valid annual selectors (2024 vs 2024-01-01, month, 6-month, direct)
    for sel_b in ("2024-01-01", "2024-01", "month:2024-01:6"):
        sim = Simulation(
            situation=two_units(
                {"or_income_tax_before_credits": {2025: 3_000, 2024: 1_000}},
                {"or_income_tax_before_credits": {2025: 3_000, sel_b: 2_000}},
            )
        )
        assert sim.calculate("or_kicker", 2025) == pytest.approx([98.63, 197.26])

    sim_dir = Simulation(
        situation=two_units(
            {"or_tax_before_credits_in_prior_year": {2025: 1_000}},
            {"or_tax_before_credits_in_prior_year": {"2025-01-01": 2_000}},
        )
    )
    assert sim_dir.calculate("or_kicker", 2025) == pytest.approx([98.63, 197.26])

    # Sparse multi-year input preserves omitted unit fallback
    sim_multi = Simulation(
        situation=two_units(
            {"or_income_tax_before_credits": {2025: 3_000, "month:2023-01:24": 2_400}}
        )
    )
    assert sim_multi.calculate("or_kicker", 2025) == pytest.approx([118.356, 295.89])

    # Short-period delete and holder-level delete stay consistent live & reloaded
    s_del = Simulation(situation=two_units())
    s_del.set_input("or_income_tax_before_credits", "2024-01-01", [500, 750])
    s_del.delete_arrays("or_income_tax_before_credits", "2024-01-01")
    s_del.drop_computed_arrays()
    assert s_del.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])
    s_d, s_df = reload_both(s_del)
    assert s_d.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])
    assert s_df.calculate("or_kicker", 2025).values == pytest.approx([295.89, 295.89])

    s_hdel = Simulation(
        situation=two_units(
            {"or_income_tax_before_credits": {2025: 3_000, 2024: 1_000}},
            {"or_income_tax_before_credits": {2025: 3_000, 2024: 1_500}},
        )
    )
    s_hdel.get_holder("or_income_tax_before_credits").delete_arrays(2024)
    s_hdel.drop_computed_arrays()
    assert s_hdel.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])

    # Mixed negative inputs preserve valid reports and never produce negative kicker
    s_neg = Simulation(situation=two_units())
    s_neg.set_input("or_income_tax_before_credits", 2024, [-100, 750])
    assert s_neg.calculate("or_kicker", 2025) == pytest.approx([295.89, 73.9725])
    s_nd, s_ndf = reload_both(s_neg)
    assert s_nd.calculate("or_kicker", 2025) == pytest.approx([295.89, 73.9725])
    assert s_ndf.calculate("or_kicker", 2025).values == pytest.approx([295.89, 73.9725])

    s_neg_dir = Simulation(situation=two_units())
    s_neg_dir.set_input("or_tax_before_credits_in_prior_year", 2025, [-100, 750])
    assert s_neg_dir.calculate("or_kicker", 2025) == pytest.approx([0.0, 73.9725])
    s_ndd, s_nddf = reload_both(s_neg_dir)
    assert s_ndd.calculate("or_kicker", 2025) == pytest.approx([0.0, 73.9725])
    assert s_nddf.calculate("or_kicker", 2025).values == pytest.approx([0.0, 73.9725])

    # Negative other-state credit cannot turn zero tax into positive kicker
    s_cred = Simulation(
        situation=two_units(
            {
                "or_income_tax_before_credits": {2025: 3_000, 2024: 0},
                "or_credit_for_taxes_paid_to_another_state": {2024: -315},
            }
        )
    )
    assert s_cred.calculate("or_kicker", 2025) == pytest.approx([0.0, 295.89])

    # Numeric string replacement and multi-year replacement stay consistent
    s_str = Simulation(
        situation=two_units(
            {"or_income_tax_before_credits": {2025: 3_000, 2024: 2_000}}
        )
    )
    s_str.set_input("or_income_tax_before_credits", 2024, ["500", "750"])
    assert s_str.calculate("or_kicker", 2025) == pytest.approx([49.315, 73.9725])
    s_sd, s_sdf = reload_both(s_str)
    assert s_sd.calculate("or_kicker", 2025) == pytest.approx([49.315, 73.9725])
    assert s_sdf.calculate("or_kicker", 2025).values == pytest.approx([49.315, 73.9725])

    s_my = Simulation(
        situation=two_units(
            {"or_income_tax_before_credits": {2025: 3_000, 2024: 2_000}}
        )
    )
    s_my.set_input("or_income_tax_before_credits", "month:2023-01:24", [3_000, 4_000])
    assert s_my.calculate("or_kicker", 2025) == pytest.approx([197.26, 197.26])
    assert s_my.to_input_dict()["or_reported_income_tax_before_credits"][
        "2023"
    ] == pytest.approx([1_000, 2_000])
    s_myd, s_mydf = reload_both(s_my)
    assert s_myd.calculate("or_kicker", 2025) == pytest.approx([197.26, 197.26])
    assert s_mydf.calculate("or_kicker", 2025).values == pytest.approx([197.26, 197.26])

    # Sparse invalid day span raises
    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        Simulation(
            situation=two_units(
                {"or_tax_before_credits_in_prior_year": {"day:2025-01-01:2": 1_000}}
            )
        )

    # Rejected entity build restores reused builder's Oregon input_buffer
    builder = SimulationBuilder()
    sit_sparse = two_units({"or_income_tax_before_credits": {2025: 3_000, 2024: 1_000}})
    sit_dense = two_units(
        {"or_income_tax_before_credits": {2025: 3_000, 2024: 500}},
        {"or_income_tax_before_credits": {2025: 3_000, 2024: 750}},
    )
    sim_ro = builder.build_from_entities(tbs, sit_sparse)
    sim_ro.make_read_only()
    with pytest.raises(ReadOnlySimulationError):
        builder.build_from_entities(tbs, sit_dense, sim_ro)
    sim_after = builder.build_from_entities(tbs, two_units())
    assert sim_after.calculate("or_kicker", 2025) == pytest.approx([98.63, 295.89])


def test_null_axis_period_uses_default_period():
    simulation = Simulation(
        default_input_period=2025,
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                },
            },
            "axes": [
                [
                    {
                        "name": "or_tax_before_credits_in_prior_year",
                        "period": None,
                        "min": 0,
                        "max": 1_000,
                        "count": 2,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    assert simulation.calculate("or_kicker", 2025) == pytest.approx(
        [0, 197.26, 98.63, 197.26]
    )


def test_sparse_malformed_annual_start_date_raises_parsing_error():
    from policyengine_core.errors import SituationParsingError

    with pytest.raises(SituationParsingError):
        Simulation(
            situation={
                "people": {"a": {}, "b": {}},
                "households": {
                    "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                    "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                },
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {
                            "year:2024-01-02:1": 2_000,
                            "2025": 3_000,
                        },
                    },
                    "b": {
                        "members": ["b"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                },
            }
        )


def test_r6_mixed_other_state_credit_selectors_preserved():
    sim = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                    "or_credit_for_taxes_paid_to_another_state": {"2024": 300},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                    "or_credit_for_taxes_paid_to_another_state": {"2024-01-01": 500},
                },
            },
        }
    )
    assert sim.calculate("or_kicker", 2025) == pytest.approx([167.671, 147.945])


def test_r6_overlapping_period_order_matches_core_single_and_multi():
    sim_alone = Simulation(
        situation={
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_code": {"2025": "OR"}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "month:2024-01:24": 5_000,
                        "2025": 3_000,
                    },
                }
            },
        }
    )
    sim_two = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "month:2024-01:24": 5_000,
                        "2025": 3_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )
    assert sim_alone.calculate("or_kicker", 2025) == pytest.approx([246.575])
    assert sim_two.calculate("or_kicker", 2025) == pytest.approx([246.575, 295.89])


def test_r6_multi_year_year_selector_invariant_to_filer_count():
    sim_alone = Simulation(
        situation={
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_code": {"2025": "OR"}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "year:2023:2": 2_400,
                        "2025": 3_000,
                    },
                }
            },
        }
    )
    sim_two = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "year:2023:2": 2_400,
                        "2025": 3_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )
    assert sim_alone.calculate("or_kicker", 2025) == pytest.approx([295.89])
    assert sim_two.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])


def test_r6_multi_year_axes_preserve_omitted_filer_kicker():
    for var_name, axis_period in (
        ("or_income_tax_before_credits", "month:2023-01:24"),
        ("or_tax_before_credits_in_prior_year", "month:2024-01:24"),
    ):
        sim = Simulation(
            situation={
                "people": {"a": {}, "b": {}},
                "households": {
                    "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                    "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                },
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                    "b": {
                        "members": ["b"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                },
                "axes": [
                    [
                        {
                            "name": var_name,
                            "period": axis_period,
                            "min": 0,
                            "max": 2_000,
                            "count": 2,
                            "index": 0,
                        }
                    ]
                ],
            }
        )
        assert sim.calculate("or_kicker", 2025) == pytest.approx(
            [0, 295.89, 98.63, 295.89]
        )


def test_r6_whole_year_day_spans_and_arithmetic_expressions():
    sim_day1 = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "day:2024-01-01:366": 2_000,
                        "2025": 3_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )
    assert sim_day1.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])

    sim_day2 = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "day:2023-01-01:731": 2_400,
                        "2025": 3_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )
    assert sim_day2.calculate("or_kicker", 2025) == pytest.approx([118.356, 295.89])

    sim_expr = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "month:2023-01:24": "1200*2",
                        "2025": 3_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )
    assert sim_expr.calculate("or_kicker", 2025) == pytest.approx([118.356, 295.89])


def test_r6_sparse_negative_direct_override_floors_to_zero():
    sim = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                    "or_tax_before_credits_in_prior_year": {"2025": -100},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
    )
    assert sim.calculate("or_kicker", 2025) == pytest.approx([0, 295.89])


def test_r6_shifted_default_period_rejected_for_scalar_inputs():
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError

    for bad_default in ("year:2025-01-02:1", "month:2025-01-02:6"):
        with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
            Simulation(
                default_input_period=bad_default,
                situation={
                    "people": {"a": {}, "b": {}},
                    "households": {
                        "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                        "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                    },
                    "tax_units": {
                        "a": {
                            "members": ["a"],
                            "or_income_tax_before_credits": {"2025": 3_000},
                            "or_tax_before_credits_in_prior_year": 1_000,
                        },
                        "b": {
                            "members": ["b"],
                            "or_income_tax_before_credits": {"2025": 3_000},
                        },
                    },
                },
            )


def test_r6_eternity_rejection_preserves_reused_builder_reports():
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system as tbs

    def two_units(a_extra=None, b_extra=None):
        a = {"members": ["a"], "or_income_tax_before_credits": {2025: 3_000}}
        b = {"members": ["b"], "or_income_tax_before_credits": {2025: 3_000}}
        if a_extra:
            a.update(a_extra)
        if b_extra:
            b.update(b_extra)
        return {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {2025: "OR"}},
                "b": {"members": ["b"], "state_code": {2025: "OR"}},
            },
            "tax_units": {"a": a, "b": b},
        }

    builder = SimulationBuilder()
    builder.build_from_entities(
        tbs,
        two_units(
            {
                "or_income_tax_before_credits": {2025: 3_000, 2024: 1_000},
                "or_tax_before_credits_in_prior_year": {2023: 500},
            }
        ),
    )
    with pytest.raises(Exception):
        builder.build_from_entities(
            tbs,
            two_units(
                {
                    "or_income_tax_before_credits": {2025: 3_000, 2024: 2_000},
                    "or_tax_before_credits_in_prior_year": {"ETERNITY": 500},
                },
                {
                    "or_income_tax_before_credits": {2025: 3_000, 2024: 2_000},
                    "or_tax_before_credits_in_prior_year": {"ETERNITY": 500},
                },
            ),
        )
    sim_after = builder.build_from_entities(tbs, two_units())
    assert sim_after.calculate("or_kicker", 2025) == pytest.approx([98.63, 295.89])


def test_r7_all_9_edge_cases():
    from decimal import Decimal
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.periods import period as as_period
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system as tbs

    # P1 #1: Overlapping multi-year axis + 2024 YEAR input stays invariant to filer count
    sit_ax_1 = {
        "people": {"a": {}},
        "households": {"a": {"members": ["a"], "state_code": {"2025": "OR"}}},
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 1_000, "2025": 3_000},
            }
        },
        "axes": [
            [
                {
                    "name": "or_income_tax_before_credits",
                    "period": "month:2023-01:24",
                    "min": 2_000,
                    "max": 4_000,
                    "count": 2,
                    "index": 0,
                }
            ]
        ],
    }
    sit_ax_2 = {
        "people": {"a": {}, "b": {}},
        "households": {
            "a": {"members": ["a"], "state_code": {"2025": "OR"}},
            "b": {"members": ["b"], "state_code": {"2025": "OR"}},
        },
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {"2024": 1_000, "2025": 3_000},
            },
            "b": {
                "members": ["b"],
                "or_income_tax_before_credits": {"2025": 3_000},
            },
        },
        "axes": [
            [
                {
                    "name": "or_income_tax_before_credits",
                    "period": "month:2023-01:24",
                    "min": 2_000,
                    "max": 4_000,
                    "count": 2,
                    "index": 0,
                }
            ]
        ],
    }
    assert Simulation(situation=sit_ax_1).calculate("or_kicker", 2025) == pytest.approx(
        [98.63, 98.63]
    )
    assert Simulation(situation=sit_ax_2).calculate("or_kicker", 2025) == pytest.approx(
        [98.63, 295.89, 98.63, 295.89]
    )

    # P1 #2: Negative direct-override axis yields zero kicker (not fallback)
    sim_neg_ax = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
            "axes": [
                [
                    {
                        "name": "or_tax_before_credits_in_prior_year",
                        "period": "2025",
                        "min": -100,
                        "max": 1_000,
                        "count": 2,
                        "index": 0,
                    }
                ]
            ],
        }
    )
    assert sim_neg_ax.calculate("or_kicker", 2025) == pytest.approx(
        [0.0, 295.89, 98.63, 295.89]
    )

    # P1 #3: Equivalent period aliases (2024-01 and month:2024-01:1) keep last value
    sim_alias = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                    "or_credit_for_taxes_paid_to_another_state": {
                        "2024-01": 100,
                        "month:2024-01:1": 300,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                    "or_credit_for_taxes_paid_to_another_state": {"2024-01-01": 500},
                },
            },
        }
    )
    assert sim_alias.calculate("or_kicker", 2025) == pytest.approx([167.671, 147.945])

    # P1 #4: Fiscal-year returns look up preceding fiscal year (ORS 291.349(5)(c))
    sim_fy = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"year:2025-07": "OR"}},
                "b": {"members": ["b"], "state_code": {"year:2025-07": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "year:2024-07": 1_000,
                        "year:2025-07": 3_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"year:2025-07": 3_000},
                },
            },
        }
    )
    assert sim_fy.calculate("or_kicker", "year:2025-07") == pytest.approx(
        [98.63, 295.89]
    )

    # P1 #5: Builder reuse updating only 2023 or passing 2024: None preserves 2024
    builder = SimulationBuilder()
    sit1 = {
        "people": {"a": {}},
        "households": {"a": {"members": ["a"], "state_code": {2025: "OR"}}},
        "tax_units": {
            "a": {
                "members": ["a"],
                "or_income_tax_before_credits": {
                    "month:2023-01:24": 2_400,
                    2025: 3_000,
                },
            }
        },
    }
    builder.build_from_entities(tbs, sit1)
    sim_b2 = builder.build_from_entities(
        tbs,
        {
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_code": {2025: "OR"}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {2023: 500, 2024: None},
                }
            },
        },
    )
    assert sim_b2.calculate("or_kicker", 2025) == pytest.approx([118.356])

    # P1 #6 (R8 P2 #11): Negative current-year tax survives export and reload in Oregon
    sim_curr_neg = Simulation(
        situation={
            "people": {
                "a": {"age": {"2025": 40}, "employment_income": {"2025": 40_000}}
            },
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2025": -100},
                }
            },
        }
    )
    assert sim_curr_neg.calculate("or_kicker", 2025) == pytest.approx([0.0])
    reloaded = SimulationBuilder().build_from_dict(tbs, sim_curr_neg.to_input_dict())
    assert reloaded.calculate("state_fips", 2025) == pytest.approx([41])
    assert reloaded.calculate("or_income_tax_before_credits", 2025) == pytest.approx(
        [-100.0]
    )
    assert reloaded.calculate("or_kicker", 2025) == pytest.approx([0.0])

    # P1 #7: Tuple axes preserve sparse handling
    sit_tup = tbs.preprocess_situation(
        {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
            "axes": (
                (
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "2024",
                        "min": 1_000,
                        "max": 2_000,
                        "count": 2,
                        "index": 0,
                    },
                ),
            ),
        },
        2025,
    )
    sim_tup = SimulationBuilder().build_from_entities(tbs, sit_tup)
    assert sim_tup.calculate("or_kicker", 2025) == pytest.approx(
        [98.63, 295.89, 197.26, 295.89]
    )

    # P1 #8: Conflicting 100000 vs 100000.05 raises; Decimal("2400") normalizes cleanly
    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        Simulation(
            situation={
                "people": {"a": {}, "b": {}},
                "households": {
                    "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                    "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                },
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {
                            "2024-01-01": 100_000,
                            "2024-01": 100_000.05,
                            "2025": 3_000,
                        },
                    },
                    "b": {
                        "members": ["b"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                },
            }
        )
    sit_dec = tbs.preprocess_situation(
        {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                "b": {"members": ["b"], "state_code": {"2025": "OR"}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "month:2023-01:24": Decimal("2400"),
                        "2025": 3_000,
                    },
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        },
        2025,
    )
    sim_dec = SimulationBuilder().build_from_entities(tbs, sit_dec)
    assert sim_dec.calculate("or_kicker", 2025) == pytest.approx([118.356, 295.89])

    # P1 #9 (R8 P2 #12): Shifted Period objects leave axes untouched and fail in builder
    for bad_p in (as_period("year:2025-01-02:1"), as_period("month:2025-01-02:6")):
        sit_bad = tbs.preprocess_situation(
            {
                "people": {"a": {}, "b": {}},
                "households": {
                    "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                    "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                },
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                    "b": {
                        "members": ["b"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                },
                "axes": [
                    [
                        {
                            "name": "or_tax_before_credits_in_prior_year",
                            "period": bad_p,
                            "min": 1_000,
                            "max": 2_000,
                            "count": 2,
                            "index": 0,
                        }
                    ]
                ],
            },
            2025,
        )
        assert sit_bad["axes"][0][0]["name"] == "or_tax_before_credits_in_prior_year"
        assert sit_bad["axes"][0][0]["period"] == bad_p
        with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
            SimulationBuilder().build_from_entities(tbs, sit_bad)

        sit_bad_def = tbs.preprocess_situation(
            {
                "people": {"a": {}, "b": {}},
                "households": {
                    "a": {"members": ["a"], "state_code": {"2025": "OR"}},
                    "b": {"members": ["b"], "state_code": {"2025": "OR"}},
                },
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                    "b": {
                        "members": ["b"],
                        "or_income_tax_before_credits": {"2025": 3_000},
                    },
                },
                "axes": [
                    [
                        {
                            "name": "or_tax_before_credits_in_prior_year",
                            "period": None,
                            "min": 1_000,
                            "max": 2_000,
                            "count": 2,
                            "index": 0,
                        }
                    ]
                ],
            },
            bad_p,
        )
        assert (
            sit_bad_def["axes"][0][0]["name"] == "or_tax_before_credits_in_prior_year"
        )
        assert sit_bad_def["axes"][0][0]["period"] is None


def test_r8_kicker_edge_cases_companion_reuse_axes_float32_and_aliases():
    from fractions import Fraction

    import numpy as np

    from policyengine_core.errors import (
        PeriodMismatchError,
        SituationParsingError,
    )
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system as tbs

    def two_or_units(a_tax, b_tax=None, axes=None):
        sit = {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_fips": {"2025": 41}},
                "b": {"members": ["b"], "state_fips": {"2025": 41}},
            },
            "tax_units": {
                "a": {"members": ["a"], "or_income_tax_before_credits": a_tax},
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": (
                        {"2025": 3_000} if b_tax is None else b_tax
                    ),
                },
            },
        }
        if axes is not None:
            sit["axes"] = axes
        return sit

    # R8 P1 #1: Multi-year set_input consults companion after reload and with 2 filers
    sim_one = Simulation(
        situation={
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                }
            },
        }
    )
    sim_one_rel = SimulationBuilder().build_from_dict(tbs, sim_one.to_input_dict())
    sim_one.set_input("or_income_tax_before_credits", "month:2023-01:24", [3_000])
    sim_one_rel.set_input("or_income_tax_before_credits", "month:2023-01:24", [3_000])
    assert sim_one.calculate("or_kicker", 2025) == pytest.approx([197.26])
    assert sim_one_rel.calculate("or_kicker", 2025) == pytest.approx([197.26])

    sim_two = Simulation(situation=two_or_units({"2024": 2_000, "2025": 3_000}))
    sim_two.set_input(
        "or_income_tax_before_credits", "month:2023-01:24", [3_000, 3_000]
    )
    assert sim_two.calculate("or_kicker", 2025) == pytest.approx([197.26, 147.945])

    # R8 P1 #2 + R9 P2 #13: Builder reuse with a one-cell 2025 axis retains the
    # multi-year buffer and preserves untouched 2024 share (2000) when 2023-01 updates
    b_reuse = SimulationBuilder()
    const_2025_axis = [
        [
            {
                "name": "or_income_tax_before_credits",
                "period": "2025",
                "min": 3_000,
                "max": 3_000,
                "count": 1,
                "index": 0,
            }
        ]
    ]
    b_reuse.build_from_entities(
        tbs,
        {
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "2023-01": 1_000,
                        "month:2023-01:24": 3_000,
                    },
                }
            },
            "axes": const_2025_axis,
        },
    )
    sim_reused = b_reuse.build_from_entities(
        tbs,
        {
            "people": {"a0": {}},
            "households": {"a0": {"members": ["a0"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a0": {
                    "members": ["a0"],
                    "or_income_tax_before_credits": {"2023-01": 500},
                }
            },
        },
    )
    assert sim_reused.calculate("or_kicker", 2025) == pytest.approx([197.26])

    # R8 P1 #3: Short-period axis does not override annual 2024 report
    sim_short_ax = Simulation(
        situation=two_or_units(
            {"2024": 1_000, "2025": 3_000},
            axes=[
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "2024-01",
                        "min": 2_000,
                        "max": 4_000,
                        "count": 2,
                        "index": 0,
                    }
                ]
            ],
        )
    )
    assert sim_short_ax.calculate("or_kicker", 2025) == pytest.approx(
        [98.63, 295.89, 98.63, 295.89]
    )

    # R8 P1 #4: Overlapping parallel multi-year axes match single-filer result
    overlap_axes = [
        [
            {
                "name": "or_income_tax_before_credits",
                "period": "month:2023-01:24",
                "min": 2_000,
                "max": 4_000,
                "count": 2,
                "index": 0,
            },
            {
                "name": "or_income_tax_before_credits",
                "period": "month:2024-01:24",
                "min": 3_000,
                "max": 5_000,
                "count": 2,
                "index": 0,
            },
        ]
    ]
    sim_overlap = Simulation(situation=two_or_units({"2025": 3_000}, axes=overlap_axes))
    assert sim_overlap.calculate("or_kicker", 2025) == pytest.approx(
        [98.63, 295.89, 197.26, 295.89]
    )

    # R8 P1 #5: Fully overwritten parallel axes preserve group cell count without crash
    sim_overwritten = Simulation(
        situation=two_or_units(
            {"2023": 500, "2024": 1_000, "2025": 3_000},
            axes=overlap_axes,
        )
    )
    assert sim_overwritten.calculate("or_kicker", 2025) == pytest.approx(
        [98.63, 295.89, 98.63, 295.89]
    )

    # R8 P1 #6: Pre-axis monthly reports + inconsistent multi-year axis raises
    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        Simulation(
            situation=two_or_units(
                {"2023-01": 500, "2024-01": 500, "2025": 3_000},
                axes=[
                    [
                        {
                            "name": "or_income_tax_before_credits",
                            "period": "month:2023-01:24",
                            "min": 2_000,
                            "max": 4_000,
                            "count": 2,
                            "index": 0,
                        }
                    ]
                ],
            )
        )

    # R8 P1 #7: Equal 1000.20 Jan 2023 and 24-month totals yield zero kicker alone & with B
    sim_f32_alone = Simulation(
        situation={
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "2023-01": 1_000.20,
                        "month:2023-01:24": 1_000.20,
                        "2025": 3_000,
                    },
                }
            },
        }
    )
    assert sim_f32_alone.calculate("or_kicker", 2025) == pytest.approx([0.0])
    sim_f32_two = Simulation(
        situation=two_or_units(
            {"2023-01": 1_000.20, "month:2023-01:24": 1_000.20, "2025": 3_000}
        )
    )
    assert sim_f32_two.calculate("or_kicker", 2025) == pytest.approx([0.0, 295.89])

    # R8 P1 #8: Float32 rounded-sum replay preserves omitted filer's kicker
    sit_f32_replay = tbs.preprocess_situation(
        two_or_units(
            {
                "2023-01": 1_000,
                "2024-01": 500.05,
                "month:2023-01:24": np.float32(1_500.05),
                "2025": 3_000,
            }
        ),
        2025,
    )
    sim_f32_replay = SimulationBuilder().build_from_entities(tbs, sit_f32_replay)
    assert sim_f32_replay.calculate("or_kicker", 2025) == pytest.approx(
        [49.31993, 295.89], rel=1e-4
    )

    # R8 P1 #9: Fraction and 0-D ndarray normalize through SimulationBuilder
    for val in (Fraction(2_000), np.array(2_000.0)):
        sit_num = tbs.preprocess_situation(
            two_or_units({"2024-01": val, "2025": 3_000}), 2025
        )
        sim_num = SimulationBuilder().build_from_entities(tbs, sit_num)
        assert sim_num.calculate("or_kicker", 2025) == pytest.approx([197.26, 295.89])

    # R8 P1 #10: Invalid alias key still raises SituationParsingError with 2 filers
    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        Simulation(
            situation=two_or_units(
                {"2024-01": "bad", "month:2024-01:1": 300, "2025": 3_000}
            )
        )


def test_r9_axes_perpendicular_duplicates_conflicts_builder_and_parsers():
    """Verify all 12 R9 P1 regressions match single-filer Core semantics alongside B."""
    import numpy as np
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as tbs

    def two_or_units(a_tax, axes=None):
        sit = {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_fips": {"2025": 41}},
                "b": {"members": ["b"], "state_fips": {"2025": 41}},
            },
            "tax_units": {
                "a": {"members": ["a"], "or_income_tax_before_credits": a_tax},
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {"2025": 3_000},
                },
            },
        }
        if axes is not None:
            sit["axes"] = axes
        return sit

    # R9 P1 #1: Short-period axis updates allocation of static multi-year report
    sim_p1 = Simulation(
        situation=two_or_units(
            {"month:2023-01:24": 3_000, "2025": 3_000},
            axes=[
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "2023-01",
                        "min": 500,
                        "max": 1_000,
                        "count": 2,
                        "index": 0,
                    }
                ]
            ],
        )
    )
    assert sim_p1.calculate("or_kicker", 2025) == pytest.approx(
        [246.575, 295.89, 197.26, 295.89]
    )

    # R9 P1 #2: Overlapping perpendicular 24-month axes in separate groups succeed
    perp_axes = [
        [
            {
                "name": "or_income_tax_before_credits",
                "period": "month:2023-01:24",
                "min": 2_000,
                "max": 4_000,
                "count": 2,
                "index": 0,
            }
        ],
        [
            {
                "name": "or_income_tax_before_credits",
                "period": "month:2024-01:24",
                "min": 3_000,
                "max": 5_000,
                "count": 2,
                "index": 0,
            }
        ],
    ]
    sim_p2 = Simulation(situation=two_or_units({"2025": 3_000}, axes=perp_axes))
    out_p2 = sim_p2.calculate("or_kicker", 2025)
    assert out_p2[0::2] == pytest.approx([98.63, 197.26, 98.63, 197.26])
    assert out_p2[1::2] == pytest.approx([295.89, 295.89, 295.89, 295.89])

    # R9 P1 #3: Genuine duplicate axes (2024 and year:2024:1) still raise ValueError
    with pytest.raises((ValueError, SituationParsingError)):
        Simulation(
            situation=two_or_units(
                {"2025": 3_000},
                axes=[
                    [
                        {
                            "name": "or_income_tax_before_credits",
                            "period": "2024",
                            "min": 1_000,
                            "max": 2_000,
                            "count": 2,
                            "index": 0,
                        },
                        {
                            "name": "or_income_tax_before_credits",
                            "period": "year:2024:1",
                            "min": 2_000,
                            "max": 3_000,
                            "count": 2,
                            "index": 0,
                        },
                    ]
                ],
            )
        )

    # R9 P1 #4: Inconsistent multi-year axis raises; consistent preserves B's $295.89
    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        Simulation(
            situation=two_or_units(
                {"2023-01": 500, "2025": 3_000},
                axes=[
                    [
                        {
                            "name": "or_income_tax_before_credits",
                            "period": "2024-01",
                            "min": 500,
                            "max": 1_000,
                            "count": 2,
                            "index": 0,
                        },
                        {
                            "name": "or_income_tax_before_credits",
                            "period": "month:2023-01:24",
                            "min": 2_000,
                            "max": 4_000,
                            "count": 2,
                            "index": 0,
                        },
                    ]
                ],
            )
        )
    sim_p4_ok = Simulation(
        situation=two_or_units(
            {"2023-01": 500, "2025": 3_000},
            axes=[
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "2024-01",
                        "min": 500,
                        "max": 1_000,
                        "count": 2,
                        "index": 0,
                    },
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "month:2023-01:24",
                        "min": 1_000,
                        "max": 1_500,
                        "count": 2,
                        "index": 0,
                    },
                ]
            ],
        )
    )
    assert sim_p4_ok.calculate("or_kicker", 2025) == pytest.approx(
        [49.315, 295.89, 98.63, 295.89]
    )

    # R9 P1 #5: 3-point interpolation midpoint stays exact 0.0 (no proxy leak)
    sim_p5 = Simulation(
        situation=two_or_units(
            {"2023-01": 1_000.20, "2025": 3_000},
            axes=[
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "period": "month:2023-01:24",
                        "min": 999.10,
                        "max": 1_001.30,
                        "count": 3,
                        "index": 0,
                    }
                ]
            ],
        )
    )
    assert sim_p5.calculate("or_kicker", 2025)[2] == pytest.approx(0.0)
    assert sim_p5.calculate("or_kicker", 2025)[3] == pytest.approx(295.89)

    # R9 P1 #7 & #8: Buffered replay midpoint zero & rollback order preservation
    const_ax = [
        [
            {
                "name": "or_income_tax_before_credits",
                "period": "2025",
                "min": 3_000,
                "max": 3_000,
                "count": 1,
                "index": 0,
            }
        ]
    ]
    b_mid = SimulationBuilder()
    b_mid.build_from_entities(
        tbs,
        {
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "month:2023-01:24": 1_000.20,
                        "2023-01": 1_000.20,
                    },
                }
            },
            "axes": const_ax,
        },
    )
    sim_mid = b_mid.build_from_entities(
        tbs,
        {
            "people": {"a0": {}},
            "households": {"a0": {"members": ["a0"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a0": {
                    "members": ["a0"],
                    "or_income_tax_before_credits": {"2023-01": 500},
                }
            },
        },
    )
    assert sim_mid.calculate("or_kicker", 2025) == pytest.approx([0.0])

    b_ord = SimulationBuilder()
    b_ord.build_from_entities(
        tbs,
        {
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "month:2023-01:24": 2_000,
                        "month:2024-01:24": 5_000,
                    },
                }
            },
            "axes": const_ax,
        },
    )
    with pytest.raises((ValueError, SituationParsingError)):
        b_ord.build_from_entities(
            tbs,
            {
                "people": {"a0": {}},
                "households": {"a0": {"members": ["a0"], "state_fips": {"2025": 41}}},
                "tax_units": {"a0": {"members": ["a0"]}},
                "axes": [
                    [
                        {
                            "name": "or_income_tax_before_credits",
                            "period": "2023-01",
                            "min": 100,
                            "max": 200,
                            "count": 2,
                            "index": 0,
                        },
                        {
                            "name": "or_income_tax_before_credits",
                            "period": "2023-01",
                            "min": 300,
                            "max": 400,
                            "count": 2,
                            "index": 0,
                        },
                    ]
                ],
            },
        )
    sim_after_err = b_ord.build_from_entities(
        tbs,
        {
            "people": {"a0": {}},
            "households": {"a0": {"members": ["a0"], "state_fips": {"2025": 41}}},
            "tax_units": {"a0": {"members": ["a0"]}},
        },
    )
    assert sim_after_err.calculate("or_kicker", 2025) == pytest.approx([98.63])

    # R9 P1 #9 & R10 P2 #14: Multi-year set_input accepts arithmetic expressions
    # through both Simulation.set_input and Holder.set_input, computing 2023 = $1,000.
    for use_holder in (False, True):
        sim_expr = Simulation(
            situation={
                "people": {"a": {}},
                "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                    }
                },
            }
        )
        if use_holder:
            sim_expr.get_holder("or_income_tax_before_credits").set_input(
                "month:2023-01:24", "1000 + 2000"
            )
        else:
            sim_expr.set_input(
                "or_income_tax_before_credits", "month:2023-01:24", "1000 + 2000"
            )
        assert sim_expr.calculate(
            "or_income_tax_before_credits", 2023
        ) == pytest.approx([1_000.0])
        assert sim_expr.calculate("or_kicker", 2025) == pytest.approx([197.26])

    # R9 P1 #10: False and b'2000' preserve omitted filer B's $295.89 proxy
    for raw_val, exp_a in ((False, 0.0), (b"2000", 197.26)):
        sit_compat = tbs.preprocess_situation(
            two_or_units({"2024-01": raw_val, "2025": 3_000}), 2025
        )
        sim_compat = SimulationBuilder().build_from_entities(tbs, sit_compat)
        assert sim_compat.calculate("or_kicker", 2025) == pytest.approx([exp_a, 295.89])

    # R9 P1 #11: 0-D float32 array widens identically and raises consistency error
    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        sit_0d = tbs.preprocess_situation(
            two_or_units(
                {
                    "2023-01": 1_000,
                    "2024-01": 500.05,
                    "month:2023-01:24": np.array(1_500.05, dtype=np.float32),
                },
                axes=const_ax,
            ),
            2025,
        )
        SimulationBuilder().build_from_entities(tbs, sit_0d)

    # R9 P1 #12: Leading-zero octal string "0123" still raises SituationParsingError
    with pytest.raises((PeriodMismatchError, SituationParsingError, ValueError)):
        Simulation(
            situation=two_or_units(
                {"2024-01": "0123", "month:2024-01:1": 300},
                axes=const_ax,
            )
        )


def test_or_kicker_r10_regressions():
    """Cover all 13 R10 P1 regressions: rollback, per-unit order/f32, closure,
    tiling, prior-build updates, native credit axes, neutralization, multi-year
    YEAR retention, and scalar-string-only expression evaluation."""
    import numpy as np
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system as tbs

    def two_units(a_tax, b_tax=None, *, axes=None, a_cred=None, rev=False):
        tu_a = {"members": ["a"]}
        if a_tax is not None:
            tu_a["or_income_tax_before_credits"] = a_tax
        if a_cred is not None:
            tu_a["or_credit_for_taxes_paid_to_another_state"] = a_cred
        tu_b = {"members": ["b"]}
        if b_tax is not None:
            tu_b["or_income_tax_before_credits"] = b_tax
        tus = {"b": tu_b, "a": tu_a} if rev else {"a": tu_a, "b": tu_b}
        sit = {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_fips": {"2025": 41}},
                "b": {"members": ["b"], "state_fips": {"2025": 41}},
            },
            "tax_units": tus,
        }
        if axes is not None:
            sit["axes"] = axes
        return sit

    # P1 #1: Rejected builder update after substantive tax write preserves
    # provenance, cache invalidation, and subsequent valid writes
    s1 = Simulation(
        situation=two_units(
            {"2024": 2_000, "2025": 3_000}, {"2024": 2_000, "2025": 3_000}
        )
    )
    br1 = s1.get_branch("child")
    assert br1.calculate("or_kicker", 2025) == pytest.approx([197.26, 197.26])
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        SimulationBuilder().build_from_entities(
            tbs,
            two_units(
                {"2024": 500},
                {"2024": 500},
                a_cred={"2024-01": 500, "month:2024-01:2": 1_000},
            ),
            simulation=br1,
        )
    assert br1.calculate("or_kicker", 2025) == pytest.approx([197.26, 197.26])
    br1.drop_computed_arrays()
    assert br1.calculate("or_kicker", 2025) == pytest.approx([197.26, 197.26])
    br1.set_input("or_credit_for_taxes_paid_to_another_state", 2024, [1_000, 1_000])
    assert br1.calculate("or_kicker", 2025) == pytest.approx([98.63, 98.63])

    # P1 #2: Tax-unit declaration order does not alter equal-size period allocation
    s2_ab = Simulation(
        situation=two_units(
            {"month:2023-01:24": 4_000, "month:2024-01:24": 5_000},
            {"month:2024-01:24": 3_000},
            rev=False,
        )
    )
    s2_ba = Simulation(
        situation=two_units(
            {"month:2023-01:24": 4_000, "month:2024-01:24": 5_000},
            {"month:2024-01:24": 3_000},
            rev=True,
        )
    )
    assert s2_ab.calculate("or_kicker", 2025)[0] == pytest.approx(197.26)
    assert s2_ba.calculate("or_kicker", 2025)[1] == pytest.approx(197.26)

    # P1 #3: Per-element float32 provenance preserves A's zero liability
    s3 = SimulationBuilder().build_from_entities(
        tbs,
        two_units(
            {
                "2022-01": 1_000,
                "2023-01": 500.19,
                "month:2022-01:36": np.float32(1_500.19),
                "2025": 3_000,
            },
            {"month:2022-01:36": 3_000, "2025": 3_000},
        ),
    )
    assert s3.calculate("or_kicker", 2025)[0] == pytest.approx(0.0)

    # P1 #4: Builder reuse merges untouched row into existing annual buffer
    b4 = SimulationBuilder()
    b4.build_from_entities(
        tbs,
        two_units(
            {"month:2023-01:24": 3_000, "2025": 3_000}, {"2024": 2_000, "2025": 3_000}
        ),
    )
    s4 = b4.build_from_entities(tbs, two_units({"2023-01": 500}, None))
    assert s4.calculate("or_kicker", 2025)[0] == pytest.approx(147.945)

    # P1 #5: Builder reuse materializes full transitive closure of overlapping periods
    const25 = [
        [
            {
                "name": "or_income_tax_before_credits",
                "period": "2025",
                "min": 3_000,
                "max": 3_000,
                "count": 1,
                "index": 0,
            }
        ]
    ]
    b5 = SimulationBuilder()
    b5.build_from_entities(
        tbs,
        {
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "month:2022-01:24": 2_000,
                        "month:2023-01:24": 5_000,
                    },
                }
            },
            "axes": const25,
        },
    )
    s5 = b5.build_from_entities(
        tbs,
        {
            "people": {"a0": {}},
            "households": {"a0": {"members": ["a0"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a0": {
                    "members": ["a0"],
                    "or_income_tax_before_credits": {"2022-01": 500},
                }
            },
        },
    )
    assert s5.calculate("or_income_tax_before_credits", 2024) == pytest.approx(
        [4_000.0]
    )

    # P1 #6: Buffered replay tiles unequal-length static and axis arrays
    for static_in, axis_spec, exp_2024 in [
        (
            {"2023-01": 500, "2025": 3_000},
            {
                "name": "or_income_tax_before_credits",
                "period": "month:2023-01:24",
                "min": 2_000,
                "max": 3_000,
                "count": 2,
                "index": 0,
            },
            [1_500.0, 2_500.0],
        ),
        (
            {"month:2023-01:24": 3_000, "2025": 3_000},
            {
                "name": "or_income_tax_before_credits",
                "period": "2023-01",
                "min": 500,
                "max": 1_000,
                "count": 2,
                "index": 0,
            },
            [2_500.0, 2_000.0],
        ),
    ]:
        b6 = SimulationBuilder()
        b6.build_from_entities(
            tbs,
            {
                "people": {"a": {}},
                "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
                "tax_units": {
                    "a": {"members": ["a"], "or_income_tax_before_credits": static_in}
                },
                "axes": [[axis_spec]],
            },
        )
        s6 = b6.build_from_entities(
            tbs,
            {
                "people": {"a0": {}, "a1": {}},
                "households": {
                    "a0": {"members": ["a0"]},
                    "a1": {"members": ["a1"]},
                },
                "tax_units": {
                    "a0": {
                        "members": ["a0"],
                        "or_income_tax_before_credits": {"2023-01": 600},
                    },
                    "a1": {"members": ["a1"]},
                },
            },
        )
        assert s6.calculate("or_income_tax_before_credits", 2024) == pytest.approx(
            exp_2024
        )

    # P1 #7: Updating existing simulation preserves prior-build companion tax
    s7 = Simulation(
        situation=two_units({"2024": 2_000, "2025": 3_000}, {"2025": 3_000})
    )
    const26 = [
        [
            {
                "name": "or_income_tax_before_credits",
                "period": "2026",
                "min": 3_000,
                "max": 3_000,
                "count": 1,
                "index": 0,
            }
        ]
    ]
    SimulationBuilder().build_from_entities(
        tbs, two_units({"month:2023-01:24": 3_000}, None, axes=const26), simulation=s7
    )
    assert s7.calculate("or_kicker", 2025)[0] == pytest.approx(197.26)

    # P1 #8 & #9: Other-state credit axes run Core-native
    s8 = Simulation(
        situation=two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2025": 3_000},
            a_cred={"month:2023-01:24": 3_000},
            axes=[
                [
                    {
                        "name": "or_credit_for_taxes_paid_to_another_state",
                        "period": "2023-01",
                        "min": 500,
                        "max": 1_000,
                        "count": 2,
                        "index": 0,
                    }
                ]
            ],
        )
    )
    assert s8.calculate("or_kicker", 2025)[0::2] == pytest.approx([49.315, 98.63])
    with pytest.raises((ValueError, SituationParsingError)):
        Simulation(
            situation=two_units(
                {"2024": 3_000, "2025": 3_000},
                {"2025": 3_000},
                axes=[
                    [
                        {
                            "name": "or_credit_for_taxes_paid_to_another_state",
                            "period": "2024",
                            "min": 100,
                            "max": 200,
                            "count": 2,
                            "index": 0,
                        },
                        {
                            "name": "or_credit_for_taxes_paid_to_another_state",
                            "period": "year:2024:1",
                            "min": 200,
                            "max": 300,
                            "count": 2,
                            "index": 0,
                        },
                    ]
                ],
            )
        )
    s9 = Simulation(
        situation=two_units(
            {"2024": 4_000, "2025": 3_000},
            {"2025": 3_000},
            axes=[
                [
                    {
                        "name": "or_credit_for_taxes_paid_to_another_state",
                        "period": "month:2023-01:24",
                        "min": 2_000,
                        "max": 4_000,
                        "count": 2,
                        "index": 0,
                    }
                ],
                [
                    {
                        "name": "or_credit_for_taxes_paid_to_another_state",
                        "period": "month:2024-01:24",
                        "min": 3_000,
                        "max": 5_000,
                        "count": 2,
                        "index": 0,
                    }
                ],
            ],
        )
    )
    assert s9.calculate("or_kicker", 2025)[0::2] == pytest.approx(
        [295.89, 197.26, 295.89, 197.26]
    )

    # P1 #10: Neutralizing or_income_tax_before_credits blocks companion fallback
    class NeutralizeOrTax(Reform):
        def apply(self):
            self.neutralize_variable("or_income_tax_before_credits")

    s10 = Simulation(
        reform=NeutralizeOrTax,
        situation=two_units({"2024": 2_000, "2025": 3_000}, {"2025": 3_000}),
    )
    assert s10.calculate("or_kicker", 2025) == pytest.approx([0.0, 0.0])

    # P1 #11: Multi-year YEAR selector stays accessible on the public variable
    s11 = Simulation(
        situation=two_units({"year:2023:2": 2_400, "2025": 3_000}, {"2025": 3_000})
    )
    assert s11.calculate("or_income_tax_before_credits", "year:2023:2")[
        0
    ] == pytest.approx(2_400.0)

    # P1 #12 & #13: Scalar-string-only expression parsing matches Core
    for val in (b"03000", ["03000"]):
        s12 = Simulation(
            situation={
                "people": {"a": {}},
                "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                    }
                },
            }
        )
        s12.set_input("or_income_tax_before_credits", "month:2023-01:24", val)
        assert s12.calculate("or_income_tax_before_credits", 2023) == pytest.approx(
            [1_000.0]
        )
    s12_bad = Simulation(
        situation={
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {"2024": 2_000, "2025": 3_000},
                }
            },
        }
    )
    with pytest.raises(ValueError):
        s12_bad.set_input(
            "or_income_tax_before_credits", "month:2023-01:24", ["1000 + 2000"]
        )
    with pytest.raises((SituationParsingError, ValueError)):
        SimulationBuilder().build_from_entities(
            tbs,
            {
                "people": {"a": {}},
                "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {
                            "month:2023-01:24": b"1000+2000",
                            "2025": 3_000,
                        },
                    }
                },
            },
        )


def test_r12_or_kicker_rollback_credit_reuse_and_export_regressions():
    """Cover R11 P0/P1 regressions: read-only rollback, provenance, kicker
    override rollback, cache invalidation, credit masks/reuse/axes/neutralize,
    and multi-year YEAR export/reload."""
    from policyengine_core.errors import (
        PeriodMismatchError,
        ReadOnlySimulationError,
        SituationParsingError,
    )
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us.system import system as tbs

    def two_units(
        a_tax=None,
        b_tax=None,
        *,
        a_cred=None,
        b_cred=None,
        a_kick=None,
        b_kick=None,
        rev=False,
    ):
        tu_a = {"members": ["a"]}
        if a_tax is not None:
            tu_a["or_income_tax_before_credits"] = a_tax
        if a_cred is not None:
            tu_a["or_credit_for_taxes_paid_to_another_state"] = a_cred
        if a_kick is not None:
            tu_a["or_kicker"] = a_kick
        tu_b = {"members": ["b"]}
        if b_tax is not None:
            tu_b["or_income_tax_before_credits"] = b_tax
        if b_cred is not None:
            tu_b["or_credit_for_taxes_paid_to_another_state"] = b_cred
        if b_kick is not None:
            tu_b["or_kicker"] = b_kick
        tus = {"b": tu_b, "a": tu_a} if rev else {"a": tu_a, "b": tu_b}
        return {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_fips": {"2025": 41}},
                "b": {"members": ["b"], "state_fips": {"2025": 41}},
            },
            "tax_units": tus,
        }

    # P0: Read-only rejected update preserves non-writable arrays
    s0 = Simulation(
        situation=two_units(
            {"2024": 2_000, "2025": 3_000}, {"2024": 2_000, "2025": 3_000}
        )
    )
    s0.make_read_only()
    with pytest.raises(ReadOnlySimulationError):
        SimulationBuilder().build_from_entities(
            tbs, two_units({"2024": 500}, {"2024": 500}), simulation=s0
        )
    assert (
        s0.get_holder("or_income_tax_before_credits").get_array("2024").flags.writeable
        is False
    )

    # P1 #1: Rejected update does not turn calculated 2024 zeros into inputs
    s1 = Simulation(situation=two_units({"2025": 3_000}, {"2025": 3_000}))
    s1.calculate("or_income_tax_before_credits", 2024)
    c1 = s1.get_branch("child")
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        SimulationBuilder().build_from_entities(
            tbs,
            two_units(
                {"2024": 500},
                {"2024": 500},
                a_cred={"2024-01": 500, "month:2024-01:2": 1_000},
            ),
            simulation=c1,
        )
    c1.drop_computed_arrays()
    assert c1.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])

    # P1 #2: Rejected update rolls back explicit or_kicker overrides
    for init_k, want_k in [({"2025": 111}, [111.0, 111.0]), (None, [197.26, 197.26])]:
        s2 = Simulation(
            situation=two_units(
                {"2024": 2_000, "2025": 3_000},
                {"2024": 2_000, "2025": 3_000},
                a_kick=init_k,
                b_kick=init_k,
            )
        )
        c2 = s2.get_branch("child")
        with pytest.raises((SituationParsingError, PeriodMismatchError)):
            SimulationBuilder().build_from_entities(
                tbs,
                two_units(
                    {"2024": 500},
                    {"2024": 500},
                    a_cred={"2024-01": 500, "month:2024-01:2": 1_000},
                    a_kick={"2025": 777},
                    b_kick={"2025": 777},
                ),
                simulation=c2,
            )
        assert c2.calculate("or_kicker", 2025) == pytest.approx(want_k)
        c2.drop_computed_arrays()
        assert c2.calculate("or_kicker", 2025) == pytest.approx(want_k)

    # P1 #3: Restored kicker cache invalidates on subsequent valid credit write
    s3 = Simulation(
        situation=two_units(
            {"2024": 2_000, "2025": 3_000}, {"2024": 2_000, "2025": 3_000}
        )
    )
    c3 = s3.get_branch("child")
    assert c3.calculate("or_kicker", 2025) == pytest.approx([197.26, 197.26])
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        SimulationBuilder().build_from_entities(
            tbs,
            two_units(
                {"2024": 500},
                {"2024": 500},
                a_cred={"2024-01": 500, "month:2024-01:2": 1_000},
            ),
            simulation=c3,
        )
    c3.set_input("or_credit_for_taxes_paid_to_another_state", 2024, [1_000, 1_000])
    assert c3.calculate("or_kicker", 2025) == pytest.approx([98.63, 98.63])

    # P1 #4: Builder reuse preserves per-filer period order on unrelated updates
    b4 = SimulationBuilder()
    b4.build_from_entities(
        tbs,
        two_units(
            {"month:2023-01:24": 4_000, "month:2024-01:24": 5_000},
            {"month:2024-01:24": 3_000},
            rev=True,
        ),
    )
    s4 = b4.build_from_entities(tbs, two_units({"2026": 2_222}, None, rev=True))
    assert s4.calculate("or_kicker", 2025)[1] == pytest.approx(197.26)

    # P1 #5: Fresh builder does not treat omitted other-state credits as zeros
    s5 = Simulation(
        situation=two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2024": 3_000, "2025": 3_000},
            b_cred={"2024": 500},
        )
    )
    SimulationBuilder().build_from_entities(
        tbs, two_units(a_cred={"month:2023-01:24": 3_000}), simulation=s5
    )
    assert [
        s5.calculate("or_credit_for_taxes_paid_to_another_state", 2023)[0],
        s5.calculate("or_credit_for_taxes_paid_to_another_state", 2024)[0],
    ] == pytest.approx([1_500.0, 1_500.0])

    # P1 #6: Buffered credit replay preserves historical amounts without negatives
    b6 = SimulationBuilder()
    b6.build_from_entities(
        tbs,
        two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2024": 3_000, "2025": 3_000},
            a_cred={"month:2023-01:24": 3_000},
            b_cred={"2023-01": 500},
        ),
    )
    s6 = b6.build_from_entities(tbs, two_units(a_cred={"2023-01": 600}))
    assert s6.calculate(
        "or_credit_for_taxes_paid_to_another_state", 2024
    ) == pytest.approx([1_500.0, 0.0])

    b6b = SimulationBuilder()
    b6b.build_from_entities(
        tbs,
        two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2024": 3_000, "2025": 3_000},
            a_cred={"month:2023-01:24": 3_000},
            b_cred={"2024": 500},
        ),
    )
    s6b = b6b.build_from_entities(tbs, two_units(a_cred={"2023-01": 600}))
    assert s6b.calculate(
        "or_credit_for_taxes_paid_to_another_state", 2024
    ) == pytest.approx([1_500.0, 500.0])

    # P1 #7: Reused builder prunes obsolete credit flags across YEAR/DAY swaps
    b7 = SimulationBuilder()
    b7.build_from_entities(tbs, two_units(a_cred={"2024": 100}))
    s7 = b7.build_from_entities(
        tbs, two_units(a_cred={"2024-01-01": 500}, b_cred={"2024": 200})
    )
    assert s7.calculate(
        "or_credit_for_taxes_paid_to_another_state", 2024
    ) == pytest.approx([500.0, 200.0])

    # P1 #8: Credit-only axis preserves inferred tax units' values
    s8 = Simulation(
        situation={
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_fips": {"2025": 41}},
                "b": {"members": ["b"], "state_fips": {"2025": 41}},
            },
            "tax_units": {"a": {"members": ["a"]}},
            "axes": [
                [
                    {
                        "name": "or_credit_for_taxes_paid_to_another_state",
                        "min": 300,
                        "max": 700,
                        "count": 2,
                        "period": 2024,
                        "index": 1,
                    }
                ]
            ],
        }
    )
    assert s8.calculate(
        "or_credit_for_taxes_paid_to_another_state", 2024
    ) == pytest.approx([0.0, 300.0, 0.0, 700.0])

    # P1 #9: Builder reuse preserves expanded credit-axis cells
    b9 = SimulationBuilder()
    b9.build_from_entities(
        tbs,
        {
            "people": {"a": {}},
            "households": {"a": {"members": ["a"], "state_fips": {"2025": 41}}},
            "tax_units": {"a": {"members": ["a"]}},
            "axes": [
                [
                    {
                        "name": "or_credit_for_taxes_paid_to_another_state",
                        "min": 500,
                        "max": 1_000,
                        "count": 2,
                        "period": 2024,
                        "index": 0,
                    }
                ]
            ],
        },
    )
    s9 = b9.build_from_entities(
        tbs,
        {
            "people": {"a0": {}, "a1": {}},
            "households": {"a0": {"members": ["a0"]}, "a1": {"members": ["a1"]}},
            "tax_units": {"a0": {"members": ["a0"]}, "a1": {"members": ["a1"]}},
        },
    )
    assert s9.calculate(
        "or_credit_for_taxes_paid_to_another_state", 2024
    ) == pytest.approx([500.0, 1_000.0])

    # P1 #10: Neutralized other-state credit skips consistency validation
    class NeutralizeOrCredit(Reform):
        def apply(self):
            self.neutralize_variable("or_credit_for_taxes_paid_to_another_state")

    s10 = Simulation(
        reform=NeutralizeOrCredit,
        situation=two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2025": 3_000},
            a_cred={"2024-01": 500, "month:2024-01:2": 1_000},
        ),
    )
    assert s10.calculate(
        "or_credit_for_taxes_paid_to_another_state", 2024
    ) == pytest.approx([0.0, 0.0])

    # P1 #11: Multi-year YEAR report survives to_input_dict() export and reload
    for sit11, want11 in [
        (
            {
                "people": {"a": {}},
                "households": {"a": {"members": ["a"]}},
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"year:2023:2": 2_400},
                    }
                },
            },
            [2_400.0],
        ),
        (
            two_units({"year:2023:2": 2_400, "2025": 3_000}, {"2025": 3_000}),
            [2_400.0, 0.0],
        ),
    ]:
        s11 = Simulation(situation=sit11)
        s11_re = Simulation(situation=s11.to_input_dict())
        assert s11_re.calculate(
            "or_income_tax_before_credits", "year:2023:2"
        ) == pytest.approx(want11)


def test_r13_or_kicker_rollback_credit_reuse_and_provenance():
    """Cover all 11 R12 P1 regressions: full atomic rollback (entities, all
    holders, _shared COW, flat builds, deep-copied buffers), pre-existing sim
    inputs on reuse, per-key rec_n order/f32 across expanded axes, and unified
    reported-credit companion across direct setters, export/reload, partial
    deletes, and child-holder default writes."""
    import numpy as np
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as tbs

    def two_units(
        a_tax=None,
        b_tax=None,
        *,
        a_cred=None,
        b_cred=None,
        rev=False,
        a_extra=None,
        b_extra=None,
        axes=None,
        full_groups=False,
    ):
        tu_a = {"members": ["a"]}
        tu_b = {"members": ["b"]}
        if a_tax is not None:
            tu_a["or_income_tax_before_credits"] = a_tax
        if b_tax is not None:
            tu_b["or_income_tax_before_credits"] = b_tax
        if a_cred is not None:
            tu_a["or_credit_for_taxes_paid_to_another_state"] = a_cred
        if b_cred is not None:
            tu_b["or_credit_for_taxes_paid_to_another_state"] = b_cred
        if a_extra:
            tu_a.update(a_extra)
        if b_extra:
            tu_b.update(b_extra)
        tus = {"b": tu_b, "a": tu_a} if rev else {"a": tu_a, "b": tu_b}
        sit = {
            "people": {"a": {}, "b": {}},
            "households": {
                "a": {"members": ["a"], "state_fips": {"2025": 41}},
                "b": {"members": ["b"], "state_fips": {"2025": 41}},
            },
            "tax_units": tus,
        }
        if full_groups:
            sit["spm_units"] = {"a": {"members": ["a"]}, "b": {"members": ["b"]}}
            sit["families"] = {"a": {"members": ["a"]}, "b": {"members": ["b"]}}
            sit["marital_units"] = {"a": {"members": ["a"]}, "b": {"members": ["b"]}}
        if axes is not None:
            sit["axes"] = axes
        return sit

    bad_cred = {"2024-01": 500, "month:2024-01:2": 1_000}

    # P1 #1: Rejected update with reversed tax-unit order preserves person kickers
    s1 = Simulation(
        situation=two_units(
            {"2024": 2_000, "2025": 2_000}, {"2024": 1_000, "2025": 1_000}
        )
    )
    c1 = s1.get_branch("child")
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        SimulationBuilder().build_from_entities(
            tbs,
            two_units({"2024": 500}, {"2024": 500}, a_cred=bad_cred, rev=True),
            simulation=c1,
        )
    assert c1.calculate("or_kicker", 2025, map_to="person") == pytest.approx(
        [197.26, 98.63]
    )
    c1.drop_computed_arrays()
    assert c1.calculate("or_kicker", 2025, map_to="person") == pytest.approx(
        [197.26, 98.63]
    )

    # P1 #2: Rejected update rolls back unrelated input changes behind cached kickers
    s2 = Simulation(
        situation=two_units(
            a_extra={"or_taxable_income": {2025: 20_000}},
            b_extra={"or_taxable_income": {2025: 20_000}},
        )
    )
    c2 = s2.get_branch("child")
    k2 = c2.calculate("or_kicker", 2025).copy()
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        SimulationBuilder().build_from_entities(
            tbs,
            two_units(a_extra={"or_taxable_income": {2025: 80_000}}, a_cred=bad_cred),
            simulation=c2,
        )
    assert c2.calculate("or_taxable_income", 2025) == pytest.approx([20_000, 20_000])
    c2.drop_computed_arrays()
    assert c2.calculate("or_kicker", 2025) == pytest.approx(k2)

    # P1 #3: Rejected update preserves _shared copy-on-write on writable child branch
    s3 = Simulation(
        situation=two_units(
            {"2024": 2_000, "2025": 2_000}, {"2024": 2_000, "2025": 2_000}
        )
    )
    c3 = s3.get_branch("child")
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        SimulationBuilder().build_from_entities(
            tbs,
            two_units({"2024": 500}, {"2024": 500}, a_cred=bad_cred),
            simulation=c3,
        )
    arr3 = c3.get_holder("or_income_tax_before_credits").get_array("2024")
    assert arr3.flags.writeable
    arr3[0] = 9_999

    # P1 #4: Flat build_from_dict updates roll back atomically
    s4 = Simulation(
        situation={
            "or_income_tax_before_credits": {
                "2024": [3_000, 3_000],
                "2025": [3_000, 3_000],
            },
            "state_fips": {"2025": [41, 41]},
        }
    )
    c4 = s4.get_branch("child")
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        SimulationBuilder().build_from_dict(
            tbs,
            {
                "or_income_tax_before_credits": {"2024": [500, 500]},
                "or_credit_for_taxes_paid_to_another_state": {
                    "2024-01": [500, 0],
                    "month:2024-01:2": [1_000, 0],
                },
            },
            simulation=c4,
        )
    assert c4.calculate("or_kicker", 2025) == pytest.approx([295.89, 295.89])

    # P1 #5: Rejected multi-year replacements do not mutate reused builder buffers
    b5 = SimulationBuilder()
    b5.build_from_entities(
        tbs, two_units({"year:2023:2": 2_400, "2024": 2_000}, {"2024": 2_000})
    )
    with pytest.raises((SituationParsingError, PeriodMismatchError)):
        b5.build_from_entities(
            tbs,
            two_units(
                {"year:2023:2": 999, "2024": 500}, {"2024": 500}, a_cred=bad_cred
            ),
        )
    s5 = b5.build_from_entities(tbs, two_units())
    assert s5.calculate("or_income_tax_before_credits", "year:2023:2") == pytest.approx(
        [2_400, 0]
    )

    # P1 #6: Reused builder preserves pre-existing simulation tax and credit inputs
    s6 = Simulation(
        situation=two_units({"2024": 2_000, "2025": 2_000}, {"2025": 2_000})
    )
    b6 = SimulationBuilder()
    b6.build_from_entities(tbs, two_units({"month:2023-01:24": 3_000}), simulation=s6)
    b6.build_from_entities(tbs, two_units({"2023": 600}), simulation=s6)
    assert s6.calculate("or_income_tax_before_credits", 2024)[0] == pytest.approx(2_000)

    s6c = Simulation(
        situation=two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2024": 3_000, "2025": 3_000},
            a_cred={"2024": 500},
        )
    )
    b6c = SimulationBuilder()
    b6c.build_from_entities(
        tbs, two_units(a_cred={"month:2023-01:24": 3_000}), simulation=s6c
    )
    b6c.build_from_entities(tbs, two_units(a_cred={"2023": 600}), simulation=s6c)
    assert s6c.calculate("or_credit_for_taxes_paid_to_another_state", 2024)[
        0
    ] == pytest.approx(500)

    # P1 #7: Expanded-axis reuse preserves declaration order and float32 provenance
    b7 = SimulationBuilder()
    b7.build_from_entities(
        tbs,
        two_units(
            {"month:2023-01:24": 4_000, "month:2024-01:24": 5_000},
            {"month:2024-01:24": 3_000},
            rev=True,
            axes=[
                [
                    {
                        "name": "employment_income",
                        "min": 0,
                        "max": 10_000,
                        "count": 2,
                        "period": 2025,
                    }
                ]
            ],
        ),
    )
    s7 = b7.build_from_entities(
        tbs,
        {
            "people": {"a0": {}, "b0": {}, "a1": {}, "b1": {}},
            "households": {
                "a0": {"members": ["a0"]},
                "b0": {"members": ["b0"]},
                "a1": {"members": ["a1"]},
                "b1": {"members": ["b1"]},
            },
            "tax_units": {
                "b0": {"members": ["b0"]},
                "a0": {
                    "members": ["a0"],
                    "or_income_tax_before_credits": {"2026": 2_222},
                },
                "b1": {"members": ["b1"]},
                "a1": {
                    "members": ["a1"],
                    "or_income_tax_before_credits": {"2026": 2_222},
                },
            },
        },
    )
    t24 = s7.calculate("or_income_tax_before_credits", 2024)
    assert [t24[1], t24[3]] == pytest.approx([2_000, 2_000])

    b7f = SimulationBuilder()
    b7f.build_from_entities(
        tbs,
        two_units(
            {
                "2022-01": 1_000,
                "2023-01": 500.19,
                "month:2022-01:36": np.float32(1_500.19),
                "2025": 3_000,
            },
            {"month:2022-01:36": 3_000, "2025": 3_000},
            axes=[
                [
                    {
                        "name": "or_credit_for_taxes_paid_to_another_state",
                        "min": 0,
                        "max": 100,
                        "count": 2,
                        "period": 2024,
                    }
                ]
            ],
        ),
    )
    s7f = b7f.build_from_entities(
        tbs,
        {
            "people": {"a0": {}, "b0": {}, "a1": {}, "b1": {}},
            "households": {
                "a0": {"members": ["a0"]},
                "b0": {"members": ["b0"]},
                "a1": {"members": ["a1"]},
                "b1": {"members": ["b1"]},
            },
            "tax_units": {
                "a0": {"members": ["a0"]},
                "b0": {"members": ["b0"]},
                "a1": {"members": ["a1"]},
                "b1": {"members": ["b1"]},
            },
        },
    )
    k7f = s7f.calculate("or_kicker", 2025)
    assert [k7f[0], k7f[2]] == pytest.approx([0.0, 0.0])

    # P1 #8: Direct sim/holder credit setters preserve omitted-credit provenance
    for via_holder in (False, True):
        s8 = Simulation(
            situation=two_units(
                {"2024": 3_000, "2025": 3_000},
                {"2024": 3_000, "2025": 3_000},
                b_cred={"2024": 500},
            )
        )
        if via_holder:
            s8.get_holder("or_credit_for_taxes_paid_to_another_state").set_input(
                "month:2023-01:24", [3_000, 500]
            )
        else:
            s8.set_input(
                "or_credit_for_taxes_paid_to_another_state",
                "month:2023-01:24",
                [3_000, 500],
            )
        assert [
            s8.calculate("or_credit_for_taxes_paid_to_another_state", 2023)[0],
            s8.calculate("or_credit_for_taxes_paid_to_another_state", 2024)[0],
        ] == pytest.approx([1_500, 1_500])

        s8j = Simulation(
            situation=two_units(
                {"2024": 3_000, "2025": 3_000},
                {"2024": 3_000, "2025": 3_000},
                b_cred={"2024": 500},
            )
        )
        if via_holder:
            s8j.get_holder("or_credit_for_taxes_paid_to_another_state").set_input(
                "2024-01", [100, 500]
            )
        else:
            s8j.set_input(
                "or_credit_for_taxes_paid_to_another_state", "2024-01", [100, 500]
            )
        assert s8j.calculate(
            "or_credit_for_taxes_paid_to_another_state", 2024
        ) == pytest.approx([100, 500])

    # P1 #9: Export and reload preserve omitted-credit provenance
    s9 = Simulation(
        situation=two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2024": 3_000, "2025": 3_000},
            b_cred={"2024": 500},
            full_groups=True,
        )
    )
    s9_re = Simulation(situation=s9.to_input_dict())
    SimulationBuilder().build_from_entities(
        tbs,
        two_units(a_cred={"month:2023-01:24": 3_000}, full_groups=True),
        simulation=s9_re,
    )
    assert s9_re.calculate("or_kicker", 2025)[0] == pytest.approx(147.945)

    # P1 #10: Partial-period credit deletions keep annual input and provenance
    for sel in ("2024-01", "2024-01-01", "month:2024-01:6"):
        s10 = Simulation(
            situation=two_units(
                {"2024": 3_000, "2025": 3_000},
                {"2024": 3_000, "2025": 3_000},
                b_cred={"2024": 500},
            )
        )
        s10.delete_arrays("or_credit_for_taxes_paid_to_another_state", sel)
        SimulationBuilder().build_from_entities(
            tbs, two_units(a_cred={"month:2023-01:24": 3_000}), simulation=s10
        )
        assert [
            s10.calculate("or_credit_for_taxes_paid_to_another_state", 2023)[0],
            s10.calculate("or_credit_for_taxes_paid_to_another_state", 2024)[0],
            s10.calculate("or_credit_for_taxes_paid_to_another_state", 2024)[1],
        ] == pytest.approx([1_500, 1_500, 500])

    # P1 #11: Direct holder write on child branch matches parent default branch
    s11 = Simulation(
        situation=two_units(
            {"2024": 3_000, "2025": 3_000},
            {"2024": 3_000, "2025": 3_000},
            b_cred={"2024": 500},
        )
    )
    c11 = s11.get_branch("child")
    c11.get_holder("or_credit_for_taxes_paid_to_another_state").set_input(
        2024, [100, 500], branch_name="child"
    )
    SimulationBuilder().build_from_entities(
        tbs, two_units(a_cred={"month:2023-01:24": 3_000}), simulation=c11
    )
    assert [
        c11.calculate("or_credit_for_taxes_paid_to_another_state", 2023)[0],
        c11.calculate("or_credit_for_taxes_paid_to_another_state", 2024)[0],
    ] == pytest.approx([2_900, 100])


def test_r14_kicker_edge_regressions():
    """Regressions for R13 P1s #1-#8 (builder reuse, float32 axes, multiyear delete, disk/COW/meta rollback)."""
    import numpy as np
    from policyengine_core.experimental.memory_config import MemoryConfig
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    from policyengine_us.system import system as tbs

    cred = "or_credit_for_taxes_paid_to_another_state"

    # P1 #1: Annual input for B preserves A's previously supplied 2024 tax & explicit 0
    for a_2024, exp_kicker in ((2_000, 197.26), (0, 0.0)):
        b1 = SimulationBuilder()
        s1 = Simulation(
            tax_benefit_system=tbs,
            situation={
                "people": {
                    "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                    "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                },
                "tax_units": {
                    "tu_a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {2024: a_2024, 2025: 3_000},
                    },
                    "tu_b": {"members": ["b"]},
                },
                "households": {
                    "h": {"members": ["a", "b"], "state_code": {2025: "OR"}}
                },
            },
        )
        b1.build_from_dict(
            tbs,
            {
                "people": {
                    "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                    "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                },
                "tax_units": {
                    "tu_a": {
                        "members": ["a"],
                        "or_income_tax_before_credits": {"month:2023-01:24": 3_000},
                    },
                    "tu_b": {
                        "members": ["b"],
                        "or_income_tax_before_credits": {2024: 500},
                    },
                },
                "households": {
                    "h": {"members": ["a", "b"], "state_code": {2025: "OR"}}
                },
            },
            s1,
        )
        assert float(s1.calculate("or_kicker", 2025)[0]) == pytest.approx(
            exp_kicker, abs=0.05
        )

    # P1 #2: Reusing a builder on a fresh writable child branch keeps inherited 2024 inputs
    b2 = SimulationBuilder()
    s2 = b2.build_from_dict(
        tbs,
        {
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        2024: 2_000,
                        "month:2023-01:24": 3_000,
                    },
                    cred: {2024: 500, "month:2023-01:24": 3_000},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    ch2 = s2.get_branch("child")
    b2.build_from_dict(
        tbs,
        {
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "tu_a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {2023: 600},
                    cred: {2023: 600},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
        ch2,
    )
    ch2.drop_computed_arrays()
    assert float(
        ch2.calculate("or_income_tax_before_credits", 2024)[0]
    ) == pytest.approx(2_000.0)
    assert float(ch2.calculate(cred, 2024)[0]) == pytest.approx(500.0)

    # P1 #3: Expanded-axis builder reuse maps reordered tax_units to retained entity IDs
    b3 = SimulationBuilder()
    s3 = b3.build_from_entities(
        tbs,
        {
            "people": {"a": {}, "b": {}},
            "tax_units": {"a": {"members": ["a"]}, "b": {"members": ["b"]}},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 40_000,
                        "max": 50_000,
                        "count": 2,
                        "period": "2025",
                    }
                ]
            ],
        },
    )
    tu_ids = list(s3.tax_unit.ids)
    p_ids = list(s3.person.ids)
    h_ids = list(s3.household.ids)
    a0, b0, a1, b1_id = tu_ids
    pa0, pb0, pa1, pb1 = p_ids
    s3_2 = b3.build_from_entities(
        tbs,
        {
            "people": {pid: {} for pid in p_ids},
            "tax_units": {
                b0: {
                    "members": [pb0],
                    "or_income_tax_before_credits": {"month:2024-01:24": 3_000},
                },
                a0: {
                    "members": [pa0],
                    "or_income_tax_before_credits": {
                        "month:2023-01:24": 4_000,
                        "month:2024-01:24": 5_000,
                    },
                },
                a1: {
                    "members": [pa1],
                    "or_income_tax_before_credits": {
                        "month:2023-01:24": 4_000,
                        "month:2024-01:24": 5_000,
                    },
                },
                b1_id: {
                    "members": [pb1],
                    "or_income_tax_before_credits": {"month:2024-01:24": 3_000},
                },
            },
            "households": {hid: {"members": [pid]} for hid, pid in zip(h_ids, p_ids)},
        },
    )
    t3_24 = s3_2.calculate("or_income_tax_before_credits", 2024)
    assert [float(t3_24[0]), float(t3_24[2])] == pytest.approx([2_000.0, 2_000.0])

    # P1 #4: Float32 axis bounds preserve float32 provenance
    s4 = SimulationBuilder().build_from_entities(
        tbs,
        {
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "2022-01": 1_000,
                        "2023-01": 500.19,
                        2025: 3_000,
                    },
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
            "axes": [
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "min": np.float32(1500.19),
                        "max": np.float32(1500.19),
                        "count": 2,
                        "period": "month:2022-01:36",
                    }
                ]
            ],
        },
    )
    assert np.allclose(s4.calculate("or_kicker", 2025), 0.0, atol=1e-4)

    # P1 #5: Multiyear deletion month:2023-07:24 clears covered 2024 credit and tax
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError

    s5 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {2024: 3_000},
                    cred: {2024: 500},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    ch5 = s5.get_branch("ch5_all")
    assert float(ch5.calculate("or_kicker", 2025)[0]) == pytest.approx(
        246.575, abs=0.05
    )
    ch5.delete_arrays(cred)
    assert float(ch5.calculate("or_kicker", 2025)[0]) == pytest.approx(295.89, abs=0.05)

    s5.delete_arrays(cred, "month:2023-07:24")
    s5.drop_computed_arrays()
    assert float(s5.calculate(cred, 2024)[0]) == 0.0
    assert float(s5.calculate("or_kicker", 2025)[0]) == pytest.approx(295.89, abs=0.01)
    s5.delete_arrays("or_income_tax_before_credits", "month:2023-07:24")
    s5.drop_computed_arrays()
    assert float(
        s5.calculate("or_income_tax_before_credits", 2024)[0]
    ) != pytest.approx(3_000.0)

    # P1 #6: Disk-backed inputs rollback on rejected flat update (including object string arrays)
    s6 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    s6.memory_config = MemoryConfig(max_memory_occupation=0)
    s6.set_input("or_income_tax_before_credits", 2024, [3_000])
    s6.set_input("tax_unit_state", 2024, ["OR"])
    assert s6.get_holder("or_income_tax_before_credits")._disk_storage is not None
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {
                "or_income_tax_before_credits": {2024: [500]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            s6,
        )
    s6.drop_computed_arrays()
    assert float(
        s6.calculate("or_income_tax_before_credits", 2024)[0]
    ) == pytest.approx(3_000.0)
    assert float(s6.calculate("or_kicker", 2025)[0]) == pytest.approx(295.89, abs=0.01)

    # P1 #7: Rollback preserves actual copy-on-write sharing for both child and parent sides
    s7 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {"members": ["a"], "or_income_tax_before_credits": {2024: 3_000}}
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    c7_a = s7.get_branch("c7a")
    c7_b = s7.get_branch("c7b")
    _ = s7.calculate("or_kicker", 2025)
    with pytest.raises(SituationParsingError):
        SimulationBuilder().build_from_entities(
            tbs,
            {
                "people": {
                    "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}
                },
                "tax_units": {
                    "a": {
                        "members": ["a"],
                        cred: {"2023-01": 100, "2024-01": 100, "month:2023-01:24": 999},
                    }
                },
                "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
            },
            s7,
        )
    ph = s7.get_holder("or_income_tax_before_credits")
    for k, arr in ph._memory_storage._arrays.items():
        if "2024" in str(k):
            arr.setflags(write=True)
            arr[0] = 9_999.0
    assert float(
        c7_a.calculate("or_income_tax_before_credits", 2024)[0]
    ) == pytest.approx(9_999.0)
    assert float(
        c7_b.calculate("or_income_tax_before_credits", 2024)[0]
    ) == pytest.approx(9_999.0)
    ka7 = s7.get_array("or_kicker", 2025)
    ka7.setflags(write=True)
    ka7[0] = 42.0
    assert float(s7.calculate("or_kicker", 2025)[0]) == pytest.approx(42.0)

    # P1 #8: Rollback restores start_instant, macro_cache_read, input_variables, and SS inputs
    s8 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2024: 35}, "employment_income": {2024: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2024: "OR"}}},
        },
    )
    c8 = s8.get_branch("c8")
    orig_si = c8.start_instant
    c8.macro_cache_read = True
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {
                "or_income_tax_before_credits": {2020: [100]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            c8,
        )
    assert c8.start_instant == orig_si
    assert c8.macro_cache_read is True
    assert "or_income_tax_before_credits" not in c8.get_input_variables()
    assert "or_reported_income_tax_before_credits" not in c8.get_input_variables()

    s8_ss = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 67}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    s8_ss.set_input("social_security_across_the_board_factor", 2025, [0.5])
    s8_ss.set_input("social_security_retirement", 2025, [3_000])
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_dict(
            tbs,
            {
                "social_security_retirement": {2025: [999]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            s8_ss,
        )
    s8_ss.drop_computed_arrays()
    assert float(
        s8_ss.calculate("social_security_retirement", 2025)[0]
    ) == pytest.approx(3_000.0)


def test_or_kicker_r15_row_written_branch_order_reorder_and_float32():
    """R15 regressions: per-row written tracking, branch precedence, reordering, float32 lists/axes, scalar companion."""
    import numpy as np
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem, Simulation

    tbs = CountryTaxBenefitSystem()

    # R15 P1 #1: Multiyear write + replacement omitting A's 2024 clears A's stale 2024
    s1 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {
                "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "c": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {2024: 1_000, 2025: 3_000},
                },
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {2024: 500, 2025: 3_000},
                },
                "c": {
                    "members": ["c"],
                    "or_income_tax_before_credits": {2024: 1_500, 2025: 3_000},
                },
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
                "hc": {"members": ["c"], "state_code": {2025: "OR"}},
            },
        },
    )
    SimulationBuilder().build_from_entities(
        tbs,
        {
            "people": {
                "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "c": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "a": {"members": ["a"], "or_income_tax_before_credits": {2025: 3_000}},
                "b": {
                    "members": ["b"],
                    "or_income_tax_before_credits": {
                        "month:2023-01:24": 1_000,
                        2025: 3_000,
                    },
                },
                "c": {
                    "members": ["c"],
                    "or_income_tax_before_credits": {2024: 500, 2025: 3_000},
                },
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
                "hc": {"members": ["c"], "state_code": {2025: "OR"}},
            },
        },
        s1,
    )
    s1.drop_computed_arrays()
    assert float(s1.calculate("or_kicker", 2025)[0]) == pytest.approx(295.89, abs=0.02)

    # R15 P1 #2: Nearer branch override beats root during builder update
    def _two(a_tax=None, b_tax=None, *, rev=False, full=False, a_extra=None):
        ta = {"members": ["a"]}
        tb = {"members": ["b"]}
        if a_tax is not None:
            ta["or_income_tax_before_credits"] = a_tax
        if b_tax is not None:
            tb["or_income_tax_before_credits"] = b_tax
        if a_extra:
            ta.update(a_extra)
        sit = {
            "people": {
                "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {"b": tb, "a": ta} if rev else {"a": ta, "b": tb},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
            },
        }
        if full:
            sit["families"] = {"fa": {"members": ["a"]}, "fb": {"members": ["b"]}}
            sit["spm_units"] = {"sa": {"members": ["a"]}, "sb": {"members": ["b"]}}
            sit["marital_units"] = {"ma": {"members": ["a"]}, "mb": {"members": ["b"]}}
        return sit

    s2 = Simulation(tax_benefit_system=tbs, situation=_two({2023: 500}))
    ch2 = s2.get_branch("child")
    ch2.set_input("or_income_tax_before_credits", 2023, [2_000, 0])
    gch2 = ch2.get_branch("grandchild")
    # Effective-branch allocation matches single-unit Core (no inherited 2023 on gch2)
    SimulationBuilder().build_from_entities(
        tbs, _two({"month:2023-01:24": 3_000}), gch2
    )
    assert float(gch2.calculate("or_kicker", 2025)[0]) == pytest.approx(
        147.945, abs=0.02
    )
    gch2b = ch2.get_branch("grandchild_own")
    gch2b.set_input("or_income_tax_before_credits", 2023, [2_000, 0])
    SimulationBuilder().build_from_entities(
        tbs, _two({"month:2023-01:24": 3_000}), gch2b
    )
    assert float(gch2b.calculate("or_kicker", 2025)[0]) == pytest.approx(
        98.63, abs=0.02
    )

    # R15 P1 #3: Ordinary reordered tax units preserve per-person prior-year liabilities
    b3 = SimulationBuilder()
    b3.build_from_entities(
        tbs, _two({"month:2023-01:24": 4_000}, {"month:2023-01:24": 1_000}, full=True)
    )
    s3 = b3.build_from_entities(
        tbs, _two({2023: 600}, {2023: 600}, rev=True, full=True)
    )
    assert np.allclose(
        s3.calculate("or_kicker", 2025, map_to="person"), [197.26, 49.315], atol=0.05
    )

    # R15 P1 #5 + #6 + #7: count=1 no-max axis, no-tax_units parallel axes, mixed float32 list, scalar companion
    s5a = SimulationBuilder().build_from_entities(
        tbs,
        {
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    "or_income_tax_before_credits": {
                        "2022-01": 1_000,
                        "2023-01": 500.19,
                        2025: 3_000,
                    },
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
            "axes": [
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "min": np.float32(1500.19),
                        "count": 1,
                        "period": "month:2022-01:36",
                    }
                ]
            ],
        },
    )
    assert np.allclose(s5a.calculate("or_kicker", 2025), 0.0, atol=1e-4)

    s5b = SimulationBuilder().build_from_entities(
        tbs,
        {
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
            "axes": [
                [
                    {
                        "name": "or_income_tax_before_credits",
                        "min": 1_000,
                        "max": 1_000,
                        "count": 2,
                        "period": "2022-01",
                    },
                    {
                        "name": "or_income_tax_before_credits",
                        "min": 500.19,
                        "max": 500.19,
                        "count": 2,
                        "period": "2023-01",
                    },
                    {
                        "name": "or_income_tax_before_credits",
                        "min": 3_000,
                        "max": 3_000,
                        "count": 2,
                        "period": "2025",
                    },
                    {
                        "name": "or_income_tax_before_credits",
                        "min": np.float32(1500.19),
                        "max": np.float32(1500.19),
                        "count": 2,
                        "period": "month:2022-01:36",
                    },
                ]
            ],
        },
    )
    assert np.allclose(s5b.calculate("or_kicker", 2025), 0.0, atol=1e-4)

    s6 = SimulationBuilder().build_from_variables(
        tbs,
        {
            "age": {2025: [35, 35]},
            "employment_income": {2025: [50_000, 50_000]},
            "state_code": {2025: ["OR", "OR"]},
            "or_income_tax_before_credits": {
                "2022-01": [1_000, 1_000],
                "2023-01": [500.19, 500.19],
                "month:2022-01:36": [np.float32(1500.19), 2_000.0],
                2025: [3_000, 3_000],
            },
        },
    )
    assert abs(float(s6.calculate("or_kicker", 2025)[0])) < 1e-4

    b7 = SimulationBuilder()
    b7.default_period = 2025
    s7 = b7.build_from_entities(
        tbs,
        _two(
            {2024: 2_000},
            a_extra={"or_reported_income_tax_before_credits": 3_000},
            full=True,
        ),
    )
    assert float(s7.calculate("or_kicker", 2025)[0]) == pytest.approx(197.26, abs=0.05)


def test_or_kicker_r16_regressions():
    """R16 regressions for all 13 R15 P1s and both P2s."""
    import numpy as np
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.experimental.memory_config import MemoryConfig
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem, Simulation

    tbs = CountryTaxBenefitSystem()
    tax = "or_income_tax_before_credits"
    rep = "or_reported_income_tax_before_credits"
    cred = "or_credit_for_taxes_paid_to_another_state"

    def _two(a_tax=None, b_tax=None, *, rev=False, full=False, a_extra=None):
        ta = {"members": ["a"]}
        tb = {"members": ["b"]}
        if a_tax is not None:
            ta[tax] = a_tax
        if b_tax is not None:
            tb[tax] = b_tax
        if a_extra:
            ta.update(a_extra)
        sit = {
            "people": {
                "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {"b": tb, "a": ta} if rev else {"a": ta, "b": tb},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
            },
        }
        if full:
            sit["families"] = {"fa": {"members": ["a"]}, "fb": {"members": ["b"]}}
            sit["spm_units"] = {"sa": {"members": ["a"]}, "sb": {"members": ["b"]}}
            sit["marital_units"] = {"ma": {"members": ["a"]}, "mb": {"members": ["b"]}}
        return sit

    def _three_base():
        return {
            "people": {
                "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "c": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {
                "a": {"members": ["a"], tax: {2024: 1_000, 2025: 3_000}},
                "b": {"members": ["b"], tax: {2024: 500, 2025: 3_000}},
                "c": {"members": ["c"], tax: {2024: 1_500, 2025: 3_000}},
            },
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
                "hc": {"members": ["c"], "state_code": {2025: "OR"}},
            },
        }

    # P1 #1: Grouped multiyear replacement clears omitted A's stale 2024 tax
    s1 = Simulation(tax_benefit_system=tbs, situation=_three_base())
    sit1_rep = _three_base()
    sit1_rep["tax_units"] = {
        "a": {"members": ["a"], tax: {2025: 3_000}},
        "b": {
            "members": ["b"],
            tax: {"month:2020-01:24": 100, "month:2023-01:24": 1_000, 2025: 3_000},
        },
        "c": {"members": ["c"], tax: {2024: 500, 2025: 3_000}},
    }
    SimulationBuilder().build_from_entities(tbs, sit1_rep, s1)
    s1.drop_computed_arrays()
    assert float(s1.calculate("or_kicker", 2025)[0]) == pytest.approx(295.89, abs=0.02)

    # P1 #2: Multiyear replacement without subsequent annual write clears A & C
    s2 = Simulation(tax_benefit_system=tbs, situation=_three_base())
    sit2_rep = _three_base()
    sit2_rep["tax_units"] = {
        "a": {"members": ["a"], tax: {2025: 3_000}},
        "b": {"members": ["b"], tax: {"month:2023-01:24": 1_000, 2025: 3_000}},
        "c": {"members": ["c"], tax: {2025: 3_000}},
    }
    SimulationBuilder().build_from_entities(tbs, sit2_rep, s2)
    s2.drop_computed_arrays()
    assert np.allclose(
        s2.calculate("or_kicker", 2025), [295.89, 49.315, 295.89], atol=0.05
    )

    # P1 #3: Child branch annual builder write targets child + clears public shadow
    s3 = Simulation(
        tax_benefit_system=tbs, situation=_two({2025: 3_000}, {2025: 3_000})
    )
    ch3 = s3.get_branch("child")
    SimulationBuilder().build_from_entities(
        tbs,
        _two(
            {"month:2023-01:24": 3_000, 2025: 3_000},
            {"month:2022-01:24": 1_000, 2024: 500, 2025: 3_000},
        ),
        ch3,
    )
    ch3.drop_computed_arrays()
    assert np.allclose(ch3.calculate("or_kicker", 2025), [147.945, 49.315], atol=0.05)

    s3b = Simulation(
        tax_benefit_system=tbs, situation=_two({2025: 3_000}, {2025: 3_000})
    )
    ch3b = s3b.get_branch("child")
    ch3b.set_input(tax, 2024, [2_000, 0])
    SimulationBuilder().build_from_entities(
        tbs, _two({2024: 1_000, 2025: 3_000}, {2025: 3_000}), ch3b
    )
    ch3b.drop_computed_arrays()
    assert np.allclose(ch3b.calculate("or_kicker", 2025), [98.63, 295.89], atol=0.05)

    # P1 #4: Inferred unit reorder + non-overlapping year reorder
    b4a = SimulationBuilder()
    b4a.build_from_entities(
        tbs, _two({"month:2023-01:24": 4_000}, {"month:2023-01:24": 1_000}, full=True)
    )
    sit4_inf = _two(None, {2023: 600}, rev=True, full=True)
    del sit4_inf["tax_units"]["a"]
    s4a = b4a.build_from_entities(tbs, sit4_inf)
    assert np.allclose(
        s4a.calculate("or_kicker", 2025, map_to="person"), [197.26, 49.315], atol=0.05
    )

    for yr_nonov in (2022, 2025):
        b4b = SimulationBuilder()
        b4b.build_from_entities(
            tbs,
            _two({"month:2023-01:24": 4_000}, {"month:2023-01:24": 1_000}, full=True),
        )
        s4b = b4b.build_from_entities(
            tbs, _two({yr_nonov: 600}, {yr_nonov: 600}, rev=True, full=True)
        )
        assert np.allclose(
            s4b.calculate("or_kicker", 2025, map_to="person"),
            [197.26, 49.315],
            atol=0.05,
        )

    # P1 #5: Deterministic ordering for overlapping public and reported inputs
    s5 = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {"month:2023-01:24": 4_000},
            {2024: 500},
            a_extra={rep: {"month:2024-01:24": 5_000}},
            full=True,
        ),
    )
    assert float(s5.calculate("or_kicker", 2025)[0]) == pytest.approx(197.26, abs=0.05)

    # P1 #6: Sparse conversion preserves public-before-reported allocation ($0 kicker)
    s6 = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2023: 1_000},
            {2025: 3_000},
            a_extra={rep: {"month:2023-01:24": 1_000}},
            full=True,
        ),
    )
    assert abs(float(s6.calculate("or_kicker", 2025)[0])) < 1e-4

    # P1 #7: Null and int/str equivalent companion keys preserve expected tax
    s7a = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2024: 2_000},
            a_extra={rep: {2024: None, 2025: 3_000}},
            full=True,
        ),
    )
    assert float(s7a.calculate("or_kicker", 2025)[0]) == pytest.approx(197.26, abs=0.05)
    for key_24 in (2024, "2024"):
        s7b = Simulation(
            tax_benefit_system=tbs,
            situation=_two(
                {2024: 2_000},
                a_extra={rep: {key_24: 500, 2025: 3_000}},
                full=True,
            ),
        )
        assert float(s7b.calculate("or_kicker", 2025)[0]) == pytest.approx(
            49.315, abs=0.05
        )

    # P1 #8: Scalar companion without default_period raises SituationParsingError
    for bad_scalar in (1_500, "not numeric"):
        with pytest.raises(SituationParsingError):
            SimulationBuilder().build_from_entities(
                tbs,
                _two(
                    {2024: 2_000, 2025: 3_000},
                    {2025: 3_000},
                    a_extra={rep: bad_scalar},
                    full=True,
                ),
            )

    # P1 #9: Conflicting 12-month write raises PeriodMismatchError against sparse annual report
    s9 = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 2_000, 2025: 3_000}, {2025: 3_000}, full=True),
    )
    with pytest.raises(PeriodMismatchError):
        s9.set_input(tax, "month:2024-01:12", [1_000, 0])

    # P1 #10: Unused max on perpendicular count=1 float32 axis stays float32
    s10 = SimulationBuilder().build_from_entities(
        tbs,
        {
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {
                "a": {
                    "members": ["a"],
                    tax: {"2022-01": 1_000, "2023-01": 500.19, 2025: 3_000},
                }
            },
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
            "axes": [
                [
                    {
                        "name": tax,
                        "min": np.float32(1500.19),
                        "max": np.float64(2000),
                        "count": 1,
                        "period": "month:2022-01:36",
                    }
                ],
                [
                    {
                        "name": "employment_income",
                        "min": 40_000,
                        "max": 50_000,
                        "count": 2,
                        "period": "2025",
                    }
                ],
            ],
        },
    )
    assert np.allclose(s10.calculate("or_kicker", 2025), 0.0, atol=1e-4)

    # P1 #11: Rejected update on reform simulation preserves baseline SS retirement
    s11 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 67}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
        reform=(),
    )
    s11.baseline.set_input("social_security_across_the_board_factor", 2025, [0.5])
    s11.baseline.set_input("social_security_retirement", 2025, [3_000])
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_dict(
            tbs,
            {
                "social_security_retirement": {2025: [999]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            s11,
        )
    s11.baseline.drop_computed_arrays()
    assert float(
        s11.baseline.calculate("social_security_retirement", 2025)[0]
    ) == pytest.approx(3_000.0)

    # P1 #12: Late SS provenance rejection rolls back _inputs_from_dataset and builder
    b12 = SimulationBuilder()
    s12 = b12.build_from_dict(
        tbs,
        _two({2024: 1_000, 2025: 3_000}, {2024: 1_500, 2025: 3_000}, full=True),
    )
    bad12 = _two({2024: 500, 2025: 3_000}, {2024: 700, 2025: 3_000}, full=True)
    bad12["_dataset_inputs"] = True
    bad12["_social_security_input_provenance"] = {"version": 3}
    with pytest.raises(ValueError):
        b12.build_from_dict(tbs, bad12, s12)
    assert not getattr(s12, "_inputs_from_dataset", False)
    s12_next = b12.build_from_dict(tbs, _two({2025: 2_500}, {2025: 2_500}, full=True))
    assert np.allclose(
        s12_next.calculate("or_kicker", 2025), [98.63, 147.945], atol=0.05
    )

    # P1 #13 + P2 #2 (child-side + writable view of read-only base): view sharing preserved
    s13 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    z13 = np.array([3_000.0], dtype=np.float32)
    v13 = z13.view()
    z13.setflags(write=False)
    s13.set_input(tax, 2024, v13)
    ch13 = s13.get_branch("child")
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {
                tax: {2024: [500]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            s13,
        )
    s13.get_array(tax, 2024)[0] = 9_999.0
    assert float(ch13.calculate(tax, 2024)[0]) == pytest.approx(9_999.0)

    # Child-side rejection preserves parent/child sharing (mutate parent before child's first read)
    s13_c = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"], tax: {2024: 3_000}}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    ch13_c = s13_c.get_branch("child")
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {
                tax: {2024: [500]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            ch13_c,
        )
    s13_c.get_array(tax, 2024)[0] = 9_999.0
    assert float(ch13_c.calculate(tax, 2024)[0]) == pytest.approx(9_999.0)

    # P2 #1: Disk-backed storage retains 1 path across 3 rejected + 3 successful replacements
    s_dk = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    s_dk.memory_config = MemoryConfig(max_memory_occupation=0)
    s_dk.set_input(tax, 2024, [3_000])
    ds_dk = s_dk.get_holder(tax)._disk_storage
    assert ds_dk is not None
    for idx_r in range(3):
        with pytest.raises(PeriodMismatchError):
            SimulationBuilder().build_from_variables(
                tbs,
                {
                    tax: {2024: [500 + idx_r]},
                    cred: {2024: [100], "month:2024-01:12": [999]},
                },
                s_dk,
            )
        SimulationBuilder().build_from_variables(
            tbs, {tax: {2024: [3_000 + idx_r + 1]}}, s_dk
        )
    assert len(ds_dk._family_files) == 1
    assert float(s_dk.calculate(tax, 2024)[0]) == pytest.approx(3_003.0)

    # P2 #2: Inferred expanded-unit (tu_a, tu_b, inferred b1) regression
    b_exp = SimulationBuilder()
    s_exp = b_exp.build_from_entities(
        tbs,
        {
            "people": {"a": {}, "b": {}},
            "tax_units": {"tu_a": {"members": ["a"]}, "tu_b": {"members": ["b"]}},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
            },
            "axes": [
                [
                    {
                        "name": "employment_income",
                        "min": 40_000,
                        "max": 50_000,
                        "count": 2,
                        "period": "2025",
                    }
                ]
            ],
        },
    )
    tu_e = list(s_exp.tax_unit.ids)
    p_e = list(s_exp.person.ids)
    h_e = list(s_exp.household.ids)
    a0, b0, a1, _b1 = tu_e
    pa0, pb0, pa1, _pb1 = p_e
    s_exp2 = b_exp.build_from_entities(
        tbs,
        {
            "people": {pid: {} for pid in p_e},
            "tax_units": {
                b0: {"members": [pb0], tax: {"month:2024-01:24": 3_000}},
                a0: {
                    "members": [pa0],
                    tax: {"month:2023-01:24": 4_000, "month:2024-01:24": 5_000},
                },
                a1: {
                    "members": [pa1],
                    tax: {"month:2023-01:24": 4_000, "month:2024-01:24": 5_000},
                },
            },
            "households": {hid: {"members": [pid]} for hid, pid in zip(h_e, p_e)},
        },
    )
    t_exp24 = s_exp2.calculate(tax, 2024)
    assert [float(t_exp24[0]), float(t_exp24[2])] == pytest.approx([2_000.0, 2_000.0])


def test_or_kicker_r17_regressions():
    """R17 regressions for all 1 P0, 16 P1s, and 2 P2s from R16."""
    import numpy as np
    from policyengine_core.data_storage import on_disk_storage
    from policyengine_core.data_storage.on_disk_storage import OnDiskStorage
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.experimental.memory_config import MemoryConfig
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem, Simulation

    tbs = CountryTaxBenefitSystem()
    tax = "or_income_tax_before_credits"
    rep = "or_reported_income_tax_before_credits"
    cred = "or_credit_for_taxes_paid_to_another_state"

    def _two(a_tax=None, b_tax=None, *, rev=False, full=False, a_extra=None):
        ta = {"members": ["a"]}
        tb = {"members": ["b"]}
        if a_tax is not None:
            ta[tax] = a_tax
        if b_tax is not None:
            tb[tax] = b_tax
        if a_extra:
            ta.update(a_extra)
        sit = {
            "people": {
                "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {"b": tb, "a": ta} if rev else {"a": ta, "b": tb},
            "households": {
                "ha": {"members": ["a"], "state_code": {2025: "OR"}},
                "hb": {"members": ["b"], "state_code": {2025: "OR"}},
            },
        }
        if full:
            sit["families"] = {"fa": {"members": ["a"]}, "fb": {"members": ["b"]}}
            sit["spm_units"] = {"sa": {"members": ["a"]}, "sb": {"members": ["b"]}}
            sit["marital_units"] = {"ma": {"members": ["a"]}, "mb": {"members": ["b"]}}
        return sit

    # P0: Rollback preserves disk-backed files loaded via OnDiskStorage.restore()
    s_p0 = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    s_p0.memory_config = MemoryConfig(max_memory_occupation=0)
    s_p0.set_input(tax, 2024, [3_000])
    ds_p0 = s_p0.get_holder(tax)._disk_storage
    assert ds_p0 is not None
    other_p0 = OnDiskStorage(ds_p0.storage_dir, preserve_storage_dir=True)
    other_p0.put(np.array([7_000], dtype=np.float32), 2023)
    ds_p0.restore()
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {cred: {2024: [100], "month:2024-01:12": [999]}},
            s_p0,
        )
    assert float(ds_p0.get(2023)[0]) == pytest.approx(7_000.0)
    assert float(other_p0.get(2023)[0]) == pytest.approx(7_000.0)

    # P1 #1: Rollback does not reauthorize writes to disk files shared across fork
    s_fk = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    s_fk.memory_config = MemoryConfig(max_memory_occupation=0)
    s_fk.set_input(tax, 2024, [3_000])
    ds_fk = s_fk.get_holder(tax)._disk_storage
    orig_fk_path = ds_fk._files["default_2024"]
    on_disk_storage._count_fork()
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {
                tax: {2024: [500]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            s_fk,
        )
    SimulationBuilder().build_from_variables(tbs, {tax: {2024: [3_001]}}, s_fk)
    assert float(np.load(orig_fk_path)[0]) == pytest.approx(3_000.0)
    assert float(s_fk.calculate(tax, 2024)[0]) == pytest.approx(3_001.0)

    # P1 #2: Expanded axis cells clear stale tax for omitted filers (single & grouped)
    ax_emp = [
        [
            {
                "name": "employment_income",
                "min": 40_000,
                "max": 50_000,
                "count": 2,
                "period": "2025",
            }
        ]
    ]
    for b_upd in (
        {"month:2023-01:24": 1_000, 2025: 3_000},
        {"month:2020-01:24": 100, "month:2023-01:24": 1_000, 2025: 3_000},
    ):
        sit_init = _two({2024: 1_000, 2025: 3_000}, {2025: 3_000}, full=True)
        sit_init["axes"] = ax_emp
        s_ax = Simulation(tax_benefit_system=tbs, situation=sit_init)
        sit_rep = _two({2025: 3_000}, b_upd, full=True)
        sit_rep["axes"] = ax_emp
        SimulationBuilder().build_from_entities(tbs, sit_rep, s_ax)
        s_ax.drop_computed_arrays()
        assert np.allclose(
            s_ax.calculate("or_kicker", 2025),
            [295.89, 49.315, 295.89, 49.315],
            atol=0.05,
        )

    # P1 #3: Annual replacements preserve untouched companion rows
    s_unt = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 2_000, 2025: 3_000}, {2025: 3_000}),
    )
    SimulationBuilder().build_from_entities(
        tbs, _two(None, {2023: 500, 2024: 500}), s_unt
    )
    s_unt.drop_computed_arrays()
    assert float(s_unt.calculate("or_kicker", 2025)[0]) == pytest.approx(
        197.26, abs=0.05
    )

    # P1 #4: Inherited public tax receives consistent omission treatment on child branch
    s_ch_om = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 1_000, 2025: 3_000}, {2024: 500, 2025: 3_000}),
    )
    ch_om = s_ch_om.get_branch("child")
    SimulationBuilder().build_from_entities(
        tbs, _two(None, {"month:2023-01:24": 1_000}), ch_om
    )
    ch_om.drop_computed_arrays()
    assert float(ch_om.calculate("or_kicker", 2025)[0]) == pytest.approx(
        295.89, abs=0.05
    )

    # P1 #5: Dense annual builder writes update existing child branch overrides
    s_ch_dn = Simulation(
        tax_benefit_system=tbs, situation=_two({2025: 3_000}, {2025: 3_000})
    )
    ch_dn = s_ch_dn.get_branch("child")
    ch_dn.set_input(tax, 2024, [2_000, 0])
    SimulationBuilder().build_from_entities(
        tbs, _two({2024: 1_000, 2025: 3_000}, {2024: 500, 2025: 3_000}), ch_dn
    )
    ch_dn.drop_computed_arrays()
    assert np.allclose(ch_dn.calculate("or_kicker", 2025), [98.63, 49.315], atol=0.05)

    # P1 #6: Reordering tax units with a fresh builder permutes retained liabilities
    s_reord = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 2_000, 2025: 3_000}, {2025: 3_000}, full=True),
    )
    SimulationBuilder().build_from_entities(
        tbs, _two({2025: 3_000}, {2025: 3_000}, rev=True, full=True), s_reord
    )
    s_reord.drop_computed_arrays()
    assert np.allclose(
        s_reord.calculate("or_kicker", 2025, map_to="person"),
        [197.26, 295.89],
        atol=0.05,
    )

    # P1 #7: Per-filer public origin isolates A's aggregate allocation from B's
    s_iso = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2023: 1_000},
            {"month:2023-01:24": 1_000},
            a_extra={rep: {"month:2023-01:24": 1_000}},
            full=True,
        ),
    )
    assert abs(float(s_iso.calculate("or_kicker", 2025)[0])) < 1e-4

    # P1 #8: Builder reuse and pre-preprocessed situation retain public-before-reported precedence
    b_p8 = SimulationBuilder()
    sit_p8 = _two(
        {2023: 1_000},
        {2025: 3_000},
        a_extra={rep: {"month:2023-01:24": 1_000}},
        full=True,
    )
    b_p8.build_from_dict(tbs, sit_p8)
    s_p8_reuse = b_p8.build_from_dict(tbs, _two({2022: 200}, {2022: 200}, full=True))
    assert abs(float(s_p8_reuse.calculate("or_kicker", 2025)[0])) < 1e-4
    sit_p8_pre = tbs.preprocess_situation(
        _two(
            {2023: 1_000},
            {2025: 3_000},
            a_extra={rep: {"month:2023-01:24": 1_000}},
            full=True,
        )
    )
    s_p8_pre = SimulationBuilder().build_from_dict(tbs, sit_p8_pre)
    assert abs(float(s_p8_pre.calculate("or_kicker", 2025)[0])) < 1e-4

    # P1 #9: Sparse companion does not erase another filer's dense annual tax
    s_p9 = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2024: 2_000, 2025: 3_000},
            {2024: 1_000, 2025: 3_000},
            a_extra={rep: {2024: 500}},
            full=True,
        ),
    )
    assert np.allclose(s_p9.calculate("or_kicker", 2025), [49.315, 98.63], atol=0.05)

    # P1 #10: Sparse merging validates colliding public inputs & conflicting aggregates
    with pytest.raises(SituationParsingError):
        Simulation(
            tax_benefit_system=tbs,
            situation=_two(
                {2024: "not numeric", 2025: 3_000},
                {2024: 1_000},
                a_extra={rep: {2024: 500}},
                full=True,
            ),
        )
    with pytest.raises(SituationParsingError):
        Simulation(
            tax_benefit_system=tbs,
            situation=_two(
                {"month:2023-01:24": 1_000},
                {2025: 3_000},
                a_extra={rep: {"month:2023-01:24": 500}},
                full=True,
            ),
        )

    # P1 #11: Whole-year DAY selector enforces annual conflict checking
    s_day = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 2_000, 2025: 3_000}, {2025: 3_000}, full=True),
    )
    with pytest.raises(PeriodMismatchError):
        s_day.set_input(tax, "day:2024-01-01:366", [1_000, 0])

    # P1 #12: Rejected direct flat build_from_variables preserves reform baseline SS retirement
    s_bv = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 67}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
        reform=(),
    )
    s_bv.baseline.set_input("social_security_across_the_board_factor", 2025, [0.5])
    s_bv.baseline.set_input("social_security_retirement", 2025, [3_000])
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {
                "social_security_retirement": {2025: [999]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            s_bv,
        )
    s_bv.baseline.drop_computed_arrays()
    assert float(
        s_bv.baseline.calculate("social_security_retirement", 2025)[0]
    ) == pytest.approx(3_000.0)

    # P1 #13: Rejected direct build_from_entities restores tax-unit ID ordering
    b_p13 = SimulationBuilder()
    s_p13 = b_p13.build_from_entities(
        tbs,
        _two({2024: 1_000, 2025: 3_000}, {2024: 1_500, 2025: 3_000}, full=True),
    )
    bad_p13 = _two(
        {2024: 500, 2025: 3_000}, {2024: 700, 2025: 3_000}, rev=True, full=True
    )
    bad_p13["_dataset_inputs"] = True
    bad_p13["_social_security_input_provenance"] = {"version": 3}
    with pytest.raises(ValueError):
        b_p13.build_from_entities(tbs, bad_p13, s_p13)
    s_p13_next = b_p13.build_from_entities(
        tbs, _two({2025: 2_500}, {2025: 2_500}, full=True)
    )
    assert np.allclose(
        s_p13_next.calculate("or_kicker", 2025), [98.63, 147.945], atol=0.05
    )

    # P1 #14: Rejected metadata updates roll back builder arrays AND axis state
    b_p14a = SimulationBuilder()
    s_p14a = b_p14a.build_from_dict(
        tbs, _two({2024: 1_000, 2025: 3_000}, {2024: 1_500, 2025: 3_000}, full=True)
    )
    bad_p14a = _two({2024: 500, 2025: 3_000}, {2024: 700, 2025: 3_000}, full=True)
    bad_p14a["people"]["a"]["age"] = {2025: 77}
    bad_p14a["households"]["ha"]["state_code"] = {2025: "CA"}
    bad_p14a["_dataset_inputs"] = True
    bad_p14a["_social_security_input_provenance"] = {"version": 3}
    with pytest.raises(ValueError):
        b_p14a.build_from_dict(tbs, bad_p14a, s_p14a)
    nxt_p14a = _two({2025: 2_500}, {2025: 2_500}, full=True)
    del nxt_p14a["people"]["a"]["age"]
    del nxt_p14a["households"]["ha"]["state_code"]
    s_p14a_next = b_p14a.build_from_dict(tbs, nxt_p14a)
    assert np.allclose(
        s_p14a_next.calculate("or_kicker", 2025), [98.63, 147.945], atol=0.05
    )

    b_p14b = SimulationBuilder()
    s_p14b = b_p14b.build_from_dict(
        tbs, _two({2024: 1_000, 2025: 3_000}, {2024: 1_500, 2025: 3_000}, full=True)
    )
    bad_p14b = _two({2024: 500, 2025: 3_000}, {2024: 700, 2025: 3_000}, full=True)
    bad_p14b["axes"] = [
        [
            {
                "name": "employment_income",
                "min": 50_000,
                "max": 50_000,
                "count": 1,
                "period": "2025",
            }
        ]
    ]
    bad_p14b["_dataset_inputs"] = True
    bad_p14b["_social_security_input_provenance"] = {"version": 3}
    with pytest.raises(ValueError):
        b_p14b.build_from_dict(tbs, bad_p14b, s_p14b)
    s_p14b_next = b_p14b.build_from_dict(
        tbs, _two({2025: 2_500}, {2025: 2_500}, full=True)
    )
    assert np.allclose(
        s_p14b_next.calculate("or_kicker", 2025), [98.63, 147.945], atol=0.05
    )

    # P1 #15: Rejected metadata restores _ltss_builder_input (TX CCS countable income)
    tx_sit = {
        "people": {
            "adult": {"age": {2025: 40}, "is_tax_unit_dependent": {2025: False}},
            "teen": {
                "age": {2025: 16},
                "is_full_time_college_student": {2025: False},
                "employment_income": {2025: 12_000},
            },
        },
        "families": {"f": {"members": ["adult", "teen"]}},
        "tax_units": {"tu": {"members": ["adult", "teen"]}},
        "spm_units": {"s": {"members": ["adult", "teen"]}},
        "marital_units": {
            "m1": {"members": ["adult"]},
            "m2": {"members": ["teen"]},
        },
        "households": {"h": {"members": ["adult", "teen"], "state_code": {2025: "TX"}}},
    }
    s_tx = SimulationBuilder().build_from_dict(tbs, tx_sit)
    before_tx = float(s_tx.calculate("tx_ccs_countable_income", "2025-01")[0])
    bad_tx = {
        "people": {
            "adult": {"age": {2025: 40}, "is_tax_unit_dependent": {2025: False}},
            "teen": {
                "age": {2025: 16},
                "is_full_time_college_student": {2025: False},
                "employment_income": {2025: 12_000},
                "is_tax_unit_dependent": {2025: False},
            },
        },
        "families": {"f": {"members": ["adult", "teen"]}},
        "tax_units": {"tu": {"members": ["adult", "teen"]}},
        "spm_units": {"s": {"members": ["adult", "teen"]}},
        "marital_units": {
            "m1": {"members": ["adult"]},
            "m2": {"members": ["teen"]},
        },
        "households": {"h": {"members": ["adult", "teen"], "state_code": {2025: "TX"}}},
        "_dataset_inputs": True,
        "_social_security_input_provenance": {"version": 3},
    }
    with pytest.raises(ValueError):
        SimulationBuilder().build_from_dict(tbs, bad_tx, s_tx)
    s_tx.drop_computed_arrays()
    assert float(
        s_tx.calculate("tx_ccs_countable_income", "2025-01")[0]
    ) == pytest.approx(before_tx)

    # P1 #16 + P2 #1: Child-side rollback preserves read-only-base NumPy view sharing
    s_ro = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    z_ro = np.array([3_000.0], dtype=np.float32)
    v_ro = z_ro.view()
    z_ro.setflags(write=False)
    s_ro.set_input(tax, 2024, v_ro)
    ch_ro = s_ro.get_branch("child")
    with pytest.raises(PeriodMismatchError):
        SimulationBuilder().build_from_variables(
            tbs,
            {
                tax: {2024: [500]},
                cred: {2024: [100], "month:2024-01:12": [999]},
            },
            ch_ro,
        )
    s_ro.get_array(tax, 2024)[0] = 9_999.0
    assert float(ch_ro.calculate(tax, 2024)[0]) == pytest.approx(9_999.0)

    # P2 #2: Unrelated builder update performs zero reads of owned disk-backed tax arrays
    s_io = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    s_io.memory_config = MemoryConfig(max_memory_occupation=0)
    for yr_io, amt_io in ((2022, 1_000), (2023, 2_000), (2024, 3_000)):
        s_io.set_input(tax, yr_io, [amt_io])
    ds_io = s_io.get_holder(tax)._disk_storage
    assert ds_io is not None
    get_calls = []
    orig_ds_get = ds_io.get

    def _counting_get(*a, **kw):
        get_calls.append((a, kw))
        return orig_ds_get(*a, **kw)

    ds_io.get = _counting_get
    SimulationBuilder().build_from_dict(tbs, {"age": {2025: [40]}}, s_io)
    assert len(get_calls) == 0


def test_r18_or_kicker_regressions():
    """Verify all R17 P0/P1 findings on copied disk storage, backup errors,
    per-situation preprocessing provenance, deferred clearing, colliding annual
    and axis inputs, insertion-order independence, builder reuse, NaN checks,
    short annual selectors, and child-branch conflict parity."""
    import copy
    import pickle
    import numpy as np
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.experimental.memory_config import MemoryConfig
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    from policyengine_us.system import system as tbs

    tax = "or_income_tax_before_credits"
    rep = "or_reported_income_tax_before_credits"
    cred = "or_credit_for_taxes_paid_to_another_state"
    p = "month:2023-01:24"

    def _two(a_tax, b_tax, *, a_extra=None, b_extra=None, full=False):
        tu_a = {"members": ["a"]}
        tu_b = {"members": ["b"]}
        if a_tax is not None:
            tu_a[tax] = a_tax
        if b_tax is not None:
            tu_b[tax] = b_tax
        if a_extra:
            tu_a.update(a_extra)
        if b_extra:
            tu_b.update(b_extra)
        sit = {
            "people": {
                "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 35}, "employment_income": {2025: 50_000}},
            },
            "tax_units": {"tu_a": tu_a, "tu_b": tu_b},
            "households": {
                "h_a": {"members": ["a"], "state_code": {2025: "OR"}},
                "h_b": {"members": ["b"], "state_code": {2025: "OR"}},
            },
        }
        if full:
            sit["families"] = {
                "f_a": {"members": ["a"]},
                "f_b": {"members": ["b"]},
            }
            sit["spm_units"] = {
                "s_a": {"members": ["a"]},
                "s_b": {"members": ["b"]},
            }
            sit["marital_units"] = {
                "m_a": {"members": ["a"]},
                "m_b": {"members": ["b"]},
            }
        return sit

    # P0 #1: Copied and pickled disk storage restores privately owned files on rejected build
    for mode in ("copy", "pickle"):
        s_cp = Simulation(
            tax_benefit_system=tbs,
            situation={
                "people": {
                    "a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}
                },
                "tax_units": {"a": {"members": ["a"]}},
                "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
            },
        )
        s_cp.memory_config = MemoryConfig(max_memory_occupation=0)
        s_cp.set_input(tax, 2024, [3_000])
        h_cp = s_cp.get_holder(tax)
        if mode == "copy":
            h_cp._disk_storage = copy.copy(h_cp._disk_storage)
        else:
            h_cp._disk_storage = pickle.loads(pickle.dumps(h_cp._disk_storage))
        s_cp.set_input(tax, 2024, [3_210])
        with pytest.raises(PeriodMismatchError):
            SimulationBuilder().build_from_variables(
                tbs,
                {
                    tax: {2024: [500]},
                    cred: {2024: [100], "month:2024-01:12": [999]},
                },
                s_cp,
            )
        s_cp.drop_computed_arrays()
        assert float(s_cp.calculate(tax, 2024)[0]) == pytest.approx(3_210.0)

    # P0 #2: Failed disk backup aborts before destructive overwrite
    s_bk = Simulation(
        tax_benefit_system=tbs,
        situation={
            "people": {"a": {"age": {2025: 35}, "employment_income": {2025: 50_000}}},
            "tax_units": {"a": {"members": ["a"]}},
            "households": {"h": {"members": ["a"], "state_code": {2025: "OR"}}},
        },
    )
    s_bk.memory_config = MemoryConfig(max_memory_occupation=0)
    s_bk.set_input(tax, 2024, [3_000])
    orig_np_load = np.load
    fired = [False]

    def _failing_load(file, *a, **kw):
        if not fired[0] and isinstance(file, str) and "default_2024" in file:
            fired[0] = True
            raise OSError("simulated backup read error")
        return orig_np_load(file, *a, **kw)

    np.load = _failing_load
    try:
        with pytest.raises(OSError, match="simulated backup read error"):
            SimulationBuilder().build_from_variables(
                tbs,
                {
                    tax: {2024: [500]},
                    cred: {2024: [100], "month:2024-01:12": [999]},
                },
                s_bk,
            )
    finally:
        np.load = orig_np_load
    s_bk.drop_computed_arrays()
    assert float(s_bk.calculate(tax, 2024)[0]) == pytest.approx(3_000.0)

    # P0 #3 & P1 #1: No cross-situation leakage and no 64-entry LRU eviction
    tbs.preprocess_situation(_two({p: 1_234}, None, a_extra={rep: {p: 500}}, full=True))
    s_iso = SimulationBuilder().build_from_entities(
        tbs, _two(None, None, a_extra={rep: {p: 500}}, full=True)
    )
    assert float(s_iso.calculate("or_kicker", 2025)[0]) == pytest.approx(
        24.6575, abs=0.05
    )

    tbs.preprocess_situation(
        _two({2023: 1_000}, None, a_extra={rep: {p: 1_000}}, full=True)
    )
    s_unch = SimulationBuilder().build_from_entities(
        tbs, _two(None, None, a_extra={rep: {p: 1_000, 2023: 1_000}}, full=True)
    )
    assert float(s_unch.calculate("or_kicker", 2025)[0]) == pytest.approx(
        49.315, abs=0.05
    )

    pp_sit = tbs.preprocess_situation(
        _two({2023: 1_000}, None, a_extra={rep: {p: 1_000}}, full=True)
    )
    for k_i in range(70):
        tbs.preprocess_situation(_two({2023: 100 + k_i}, None, full=True))
    s_ev = SimulationBuilder().build_from_entities(tbs, pp_sit)
    assert float(s_ev.calculate("or_kicker", 2025)[0]) == pytest.approx(0.0, abs=0.01)

    # P1 #2: Fresh-builder reordering preserves inherited liabilities on child branches
    s_ch_re = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2024: 2_000, 2025: 3_000}, {2024: 3_000, 2025: 3_000}, full=True
        ),
    )
    ch_re = s_ch_re.get_branch("child")
    rev_sit = _two(None, None, full=True)
    rev_sit["tax_units"] = {
        "tu_b": rev_sit["tax_units"]["tu_b"],
        "tu_a": rev_sit["tax_units"]["tu_a"],
    }
    SimulationBuilder().build_from_entities(tbs, rev_sit, ch_re)
    ch_re.drop_computed_arrays()
    assert [float(x) for x in ch_re.calculate("or_kicker", 2025)] == pytest.approx(
        [295.89, 197.26], abs=0.05
    )
    assert [
        float(x)
        for x in ch_re.map_result(
            ch_re.calculate("or_kicker", 2025), "tax_unit", "person"
        )
    ] == pytest.approx([197.26, 295.89], abs=0.05)

    # P1 #3: Deferred omission clearing across equivalent period selectors
    for b_sel in (2024, "day:2024-01-01:366", "2024-01"):
        s_def = Simulation(
            tax_benefit_system=tbs,
            situation=_two({2024: 2_000, 2025: 3_000}, {2025: 3_000}, full=True),
        )
        SimulationBuilder().build_from_entities(
            tbs, _two({p: 3_000}, {b_sel: 500}, full=True), s_def
        )
        assert float(s_def.calculate("or_kicker", 2025)[0]) == pytest.approx(
            197.26, abs=0.05
        )

    # P1 #4: Annual public collision preserves Phase 1 amount for aggregate allocation
    s_ann_d = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2023: 1_000}, {2023: 20}, a_extra={rep: {p: 1_000, 2023: 500}}, full=True
        ),
    )
    s_ann_s = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2023: 1_000}, {2025: 20}, a_extra={rep: {p: 1_000, 2023: 500}}, full=True
        ),
    )
    assert float(s_ann_d.calculate("or_kicker", 2025)[0]) == pytest.approx(
        0.0, abs=0.01
    )
    assert float(s_ann_s.calculate("or_kicker", 2025)[0]) == pytest.approx(
        0.0, abs=0.01
    )

    # P1 #5: Public axes do not overwrite reported values and preserve aggregate conflicts
    sit_ax = _two(None, None, a_extra={rep: {2024: 500}}, full=True)
    sit_ax["axes"] = [
        [{"name": tax, "min": 1_000, "max": 2_000, "count": 2, "period": 2024}]
    ]
    s_ax = Simulation(tax_benefit_system=tbs, situation=sit_ax)
    k_ax = s_ax.calculate("or_kicker", 2025)
    assert [float(k_ax[0]), float(k_ax[2])] == pytest.approx([49.315, 49.315], abs=0.05)

    sit_ax_c = _two(None, None, a_extra={rep: {p: 500}}, full=True)
    sit_ax_c["axes"] = [
        [{"name": tax, "min": 1_000, "max": 2_000, "count": 2, "period": p}]
    ]
    with pytest.raises((PeriodMismatchError, SituationParsingError)):
        Simulation(tax_benefit_system=tbs, situation=sit_ax_c)

    # P1 #6: Public and reported aggregate ordering is independent of variable insertion order
    x = "month:2022-01:24"
    y = "month:2023-01:24"
    s_ord1 = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            None,
            None,
            a_extra={rep: {y: 1_500, x: 2_000}, tax: {x: 2_000, y: 1_500}},
            full=True,
        ),
    )
    s_ord2 = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            None,
            None,
            a_extra={tax: {x: 2_000, y: 1_500}, rep: {y: 1_500, x: 2_000}},
            full=True,
        ),
    )
    assert float(s_ord1.calculate("or_kicker", 2025)[0]) == pytest.approx(
        49.315, abs=0.05
    )
    assert float(s_ord2.calculate("or_kicker", 2025)[0]) == pytest.approx(
        49.315, abs=0.05
    )

    # P1 #7: Builder reuse does not resurrect removed public-origin metadata
    b_p7 = SimulationBuilder()
    b_p7.build_from_entities(tbs, _two({2023: 1_000}, None, full=True))
    s_p7_1 = b_p7.build_from_entities(
        tbs, _two(None, None, a_extra={rep: {p: 1_000, 2023: 1_000}}, full=True)
    )
    assert float(s_p7_1.calculate("or_kicker", 2025)[0]) == pytest.approx(
        49.315, abs=0.05
    )

    # P1 #8: Builder reuse preserves colliding public inputs
    m_p = "month:2022-01:36"
    n_p = "month:2024-01:24"
    b_p8 = SimulationBuilder()
    s_p8_1 = b_p8.build_from_entities(
        tbs,
        _two(
            {m_p: 1_500},
            {2025: 3_000},
            a_extra={rep: {m_p: 1_500, n_p: 1_500}},
            full=True,
        ),
    )
    assert float(s_p8_1.calculate("or_kicker", 2025)[0]) == pytest.approx(
        49.315, abs=0.05
    )
    s_p8_2 = b_p8.build_from_entities(tbs, _two({2020: 100}, {2020: 100}, full=True))
    assert float(s_p8_2.calculate("or_kicker", 2025)[0]) == pytest.approx(
        49.315, abs=0.05
    )

    # P1 #9: Colliding NaN public inputs still raise Core validation error
    with pytest.raises((ValueError, SituationParsingError)):
        Simulation(
            tax_benefit_system=tbs,
            situation=_two(
                {2024: float("nan")}, None, a_extra={rep: {2024: 500}}, full=True
            ),
        )

    # P1 #10 & #11: Short annual selectors enforce root conflicts, and child branches match dense
    for sel_s in ("2024-01-01", "2024-01", "month:2024-01:6"):
        s_sh = Simulation(
            tax_benefit_system=tbs,
            situation=_two({2024: 2_000, 2025: 3_000}, {2025: 3_000}, full=True),
        )
        with pytest.raises(PeriodMismatchError):
            s_sh.set_input(tax, sel_s, [1_000, 0])

    for sel_c in ("day:2024-01-01:366", "month:2024-01:12"):
        s_ch = Simulation(
            tax_benefit_system=tbs,
            situation=_two({2024: 2_000, 2025: 3_000}, {2025: 3_000}, full=True),
        )
        ch = s_ch.get_branch("child")
        ch.set_input(tax, sel_c, [1_000, 0])
        assert float(ch.calculate("or_kicker", 2025)[0]) == pytest.approx(
            98.63, abs=0.05
        )


def test_r19_regressions(tmp_path):
    """Verify all 6 P0s and 10 P1s from Round 18 review."""
    import copy
    import json
    import os
    import numpy as np
    from policyengine_core.data_storage import OnDiskStorage
    from policyengine_core.data_storage import on_disk_storage as _ods_mod
    from policyengine_core.errors import PeriodMismatchError, SituationParsingError
    from policyengine_core.experimental.memory_config import MemoryConfig
    from policyengine_core.reforms import Reform
    from policyengine_core.simulations.simulation_builder import SimulationBuilder
    import policyengine_us.system as us_sys
    import policyengine_us.tools.or_kicker as ok_mod
    from policyengine_us.system import system as tbs

    tax = "or_income_tax_before_credits"
    rep = "or_reported_income_tax_before_credits"
    cred = "or_credit_for_taxes_paid_to_another_state"
    p = "month:2023-01:24"

    def _two(a_tax=None, b_tax=None, *, a_extra=None, b_extra=None, axes=None):
        tu_a = {"members": ["a"]}
        tu_b = {"members": ["b"]}
        if a_tax is not None:
            tu_a[tax] = a_tax
        if b_tax is not None:
            tu_b[tax] = b_tax
        if a_extra:
            tu_a.update(a_extra)
        if b_extra:
            tu_b.update(b_extra)
        sit = {
            "people": {
                "a": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
                "b": {"age": {2025: 40}, "employment_income": {2025: 50_000}},
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2025: "OR"}},
                "hh_b": {"members": ["b"], "state_code": {2025: "OR"}},
            },
            "tax_units": {"tu_a": tu_a, "tu_b": tu_b},
        }
        if axes is not None:
            sit["axes"] = axes
        return sit

    # P0 #1: Empty axes list from preprocessed fragment does not leak provenance
    a1 = _two({p: 1_234}, None, a_extra={rep: {p: 500}})
    pp1 = tbs.preprocess_situation({"tax_units": a1["tax_units"], "axes": []})
    b1 = _two(None, None, a_extra={rep: {p: 500}})
    b1["axes"] = copy.deepcopy(pp1["axes"])
    s_p0_1 = SimulationBuilder().build_from_entities(tbs, b1)
    assert float(s_p0_1.calculate("or_kicker", 2025)[0]) == pytest.approx(
        24.6575, abs=0.05
    )

    # P0 #2: Failed snapshot creation resets OR_SNAPSHOT_ACTIVE and OR_DISK_BACKUP
    s_p0_2 = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 3_000, 2025: 3_000}, {2025: 3_000}),
    )
    b_p0_2 = SimulationBuilder()
    orig_snap = us_sys.snapshot_or_build_simulation
    called = [False]

    def _boom_snap(*a, **kw):
        if not called[0]:
            called[0] = True
            raise MemoryError("simulated snapshot OOM")
        return orig_snap(*a, **kw)

    us_sys.snapshot_or_build_simulation = _boom_snap
    try:
        with pytest.raises(MemoryError):
            b_p0_2.build_from_entities(tbs, _two({2024: 500}, None), s_p0_2)
    finally:
        us_sys.snapshot_or_build_simulation = orig_snap
    assert ok_mod.OR_SNAPSHOT_ACTIVE.get() is None
    assert ok_mod.OR_DISK_BACKUP.get() is None
    with pytest.raises(SituationParsingError):
        b_p0_2.build_from_entities(
            tbs,
            _two(
                {2024: 500},
                None,
                a_extra={cred: {"2024-01": 500, "month:2024-01:2": 1_000}},
            ),
            s_p0_2,
        )
    s_p0_2.drop_computed_arrays()
    assert float(s_p0_2.calculate(tax, 2024)[0]) == pytest.approx(3_000.0)

    # P0 #3: Mid-build fork between disk overwrite and rollback restores via private file
    s_fork = Simulation(
        tax_benefit_system=tbs,
        situation=_two(None, None),
    )
    s_fork.memory_config = MemoryConfig(max_memory_occupation=0)
    s_fork.set_input(tax, 2024, [3_000.0, 3_000.0])
    h_fork = s_fork.get_holder(tax)
    ds_fork = h_fork._disk_storage
    assert ds_fork is not None
    orig_fork_path = ds_fork._files["default_2024"]
    orig_put_f = OnDiskStorage.put
    forked_once = [False]

    def _fork_after_put(self_ds, val, per, *a, **kw):
        res = orig_put_f(self_ds, val, per, *a, **kw)
        if self_ds is ds_fork and not forked_once[0]:
            forked_once[0] = True
            _ods_mod._count_fork()
        return res

    OnDiskStorage.put = _fork_after_put
    try:
        with pytest.raises(SituationParsingError):
            SimulationBuilder().build_from_entities(
                tbs,
                _two(
                    {2024: 500},
                    {2024: 500},
                    a_extra={cred: {"2024-01": 500, "month:2024-01:2": 1_000}},
                ),
                s_fork,
            )
    finally:
        OnDiskStorage.put = orig_put_f
    assert forked_once[0]
    assert ds_fork._files["default_2024"] != orig_fork_path
    assert float(np.load(orig_fork_path)[0]) == pytest.approx(500.0)
    s_fork.drop_computed_arrays()
    assert float(s_fork.calculate(tax, 2024)[0]) == pytest.approx(3_000.0)

    # P0 #4: Parent rollback preserves interleaved child-branch disk inputs
    s_par = Simulation(
        tax_benefit_system=tbs,
        situation=_two(None, None),
    )
    s_par.memory_config = MemoryConfig(max_memory_occupation=0)
    s_par.set_input(tax, 2024, [3_000.0, 3_000.0])
    ch_par = s_par.get_branch("child")
    ch_par.memory_config = MemoryConfig(max_memory_occupation=0)
    orig_put_p = OnDiskStorage.put
    interleaved = [False]

    def _interleave_child(self_ds, val, per, *a, **kw):
        res = orig_put_p(self_ds, val, per, *a, **kw)
        if not interleaved[0] and kw.get("branch_name", "default") == "default":
            interleaved[0] = True
            ch_par.set_input(tax, 2023, [4_700.0, 4_700.0])
        return res

    OnDiskStorage.put = _interleave_child
    try:
        with pytest.raises(SituationParsingError):
            SimulationBuilder().build_from_entities(
                tbs,
                _two(
                    {2024: 500},
                    {2024: 500},
                    a_extra={cred: {"2024-01": 500, "month:2024-01:2": 1_000}},
                ),
                s_par,
            )
    finally:
        OnDiskStorage.put = orig_put_p
    assert interleaved[0]
    assert float(ch_par.calculate(tax, 2023)[0]) == pytest.approx(4_700.0)

    # P0 #5: Unexpected os.listdir OSError during snapshot aborts instead of deleting preexisting files
    ds_enum_dir = tmp_path / "enum_ds"
    ds_enum_dir.mkdir()
    ds1 = OnDiskStorage(str(ds_enum_dir))
    ds2 = OnDiskStorage(str(ds_enum_dir))
    ds2.put(np.array([7_000.0, 7_000.0], dtype=np.float32), 2023)
    s_enum = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 3_000, 2025: 3_000}, {2025: 3_000}),
    )
    s_enum.get_holder(tax)._disk_storage = ds1
    orig_listdir = os.listdir

    def _fail_listdir(path):
        if str(ds_enum_dir) in str(path):
            raise PermissionError("simulated listdir error")
        return orig_listdir(path)

    os.listdir = _fail_listdir
    try:
        with pytest.raises(PermissionError):
            SimulationBuilder().build_from_entities(
                tbs,
                _two(
                    {2023: 500},
                    {2023: 500},
                    a_extra={cred: {"2024-01": 500, "month:2024-01:2": 1_000}},
                ),
                s_enum,
            )
    finally:
        os.listdir = orig_listdir
    assert float(ds2.get(2023)[0]) == pytest.approx(7_000.0)

    # P0 #6: Primary restoration error still rolls back reform baseline
    no_op_ref = Reform.from_dict({}, country_id="us")
    s_ref = Simulation(
        reform=no_op_ref,
        situation={
            "people": {
                "a": {
                    "age": {2024: 66, 2025: 67},
                    "social_security_retirement": {2024: 3_000},
                },
                "b": {"age": {2025: 40}},
            },
            "households": {
                "hh_a": {"members": ["a"], "state_code": {2024: "OR", 2025: "OR"}},
                "hh_b": {"members": ["b"], "state_code": {2024: "OR", 2025: "OR"}},
            },
            "tax_units": {
                "tu_a": {"members": ["a"]},
                "tu_b": {"members": ["b"]},
            },
        },
    )
    s_ref.memory_config = MemoryConfig(max_memory_occupation=0)
    s_ref.set_input(tax, 2024, [3_000.0, 3_000.0])
    ds_ref = s_ref.get_holder(tax)._disk_storage
    assert ds_ref is not None
    orig_np_save = np.save

    def _fail_restore_save(path, arr, *a, **kw):
        if ds_ref.storage_dir in str(path) and float(arr[0]) == 3_000.0:
            raise OSError("simulated restore save error")
        return orig_np_save(path, arr, *a, **kw)

    np.save = _fail_restore_save
    try:
        with pytest.raises(OSError):
            SimulationBuilder().build_from_entities(
                tbs,
                {
                    "people": {
                        "a": {
                            "age": {2024: 66, 2025: 67},
                            "social_security_retirement": {2024: 1_500},
                        },
                        "b": {"age": {2025: 40}},
                    },
                    "households": {
                        "hh_a": {
                            "members": ["a"],
                            "state_code": {2024: "OR", 2025: "OR"},
                        },
                        "hh_b": {
                            "members": ["b"],
                            "state_code": {2024: "OR", 2025: "OR"},
                        },
                    },
                    "tax_units": {
                        "tu_a": {
                            "members": ["a"],
                            tax: {2024: 500},
                            cred: {"2024-01": 500, "month:2024-01:2": 1_000},
                        },
                        "tu_b": {"members": ["b"], tax: {2024: 500}},
                    },
                },
                s_ref,
            )
    finally:
        np.save = orig_np_save
    if s_ref.baseline is not None:
        s_ref.baseline.drop_computed_arrays()
        assert float(
            s_ref.baseline.calculate("social_security_retirement", 2024)[0]
        ) == pytest.approx(3_000.0)

    # P1 #1: Reordering inherited liabilities preserves branch ownership & delete-override
    s_ro = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 2_000, 2025: 3_000}, {2024: 3_000, 2025: 3_000}),
    )
    ch_ro = s_ro.get_branch("child")
    rev_ro = _two(None, None)
    rev_ro["tax_units"] = {
        "tu_b": rev_ro["tax_units"]["tu_b"],
        "tu_a": rev_ro["tax_units"]["tu_a"],
    }
    SimulationBuilder().build_from_entities(tbs, rev_ro, ch_ro)
    ch_ro.set_input(tax, "2024-01", [1_000.0, 1_000.0])
    assert [float(x) for x in ch_ro.calculate(tax, 2024)] == pytest.approx(
        [1_000.0, 1_000.0]
    )
    s_ro2 = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 2_000, 2025: 3_000}, {2024: 3_000, 2025: 3_000}),
    )
    ch_ro2 = s_ro2.get_branch("child")
    ch_ro2.set_input(tax, 2024, [1_000.0, 1_000.0])
    SimulationBuilder().build_from_entities(tbs, rev_ro, ch_ro2)
    ch_ro2.get_holder(tax).delete_arrays(2024, branch_name="child")
    ch_ro2.drop_computed_arrays()
    assert [
        float(x)
        for x in ch_ro2.map_result(
            ch_ro2.calculate("or_kicker", 2025), "tax_unit", "person"
        )
    ] == pytest.approx([197.26, 295.89], abs=0.05)

    # P1 #2: Child entity builds allocate public aggregates against eff_branch only
    s_ch_al = Simulation(
        tax_benefit_system=tbs,
        situation=_two({2024: 2_000, 2025: 3_000}, {2024: 2_000, 2025: 3_000}),
    )
    ch_al = s_ch_al.get_branch("child_a")
    SimulationBuilder().build_from_entities(tbs, _two({p: 1_000}, None), ch_al)
    assert float(ch_al.calculate("or_kicker", 2025)[0]) == pytest.approx(
        49.315, abs=0.05
    )
    ch_al2 = s_ch_al.get_branch("child_b")
    SimulationBuilder().build_from_entities(tbs, _two({"2024-01": 1_000}, None), ch_al2)
    assert float(ch_al2.calculate("or_kicker", 2025)[0]) == pytest.approx(
        98.63, abs=0.05
    )

    # P1 #3 & P1 #4: Reordering with builder reuse or preprocessing keeps collisions on tu_a
    d_col = _two({2023: 1_000}, None, a_extra={rep: {p: 1_000, 2023: 500}})
    b_col = SimulationBuilder()
    b_col.build_from_entities(tbs, _two(None, None))
    d_col_rev = copy.deepcopy(d_col)
    d_col_rev["tax_units"]["tu_a"] = d_col_rev["tax_units"].pop("tu_a")
    s_col_re = b_col.build_from_entities(tbs, d_col_rev)
    assert float(s_col_re.calculate("or_kicker", 2025)[1]) == pytest.approx(
        0.0, abs=0.01
    )

    pp_col = tbs.preprocess_situation(copy.deepcopy(d_col))
    pp_col["tax_units"]["tu_a"] = pp_col["tax_units"].pop("tu_a")
    s_col_pp = SimulationBuilder().build_from_entities(tbs, pp_col)
    assert float(s_col_pp.calculate("or_kicker", 2025)[1]) == pytest.approx(
        0.0, abs=0.01
    )

    # P1 #5: Non-canonical axis period "year:2023" survives preprocess_situation
    sit_yr_ax = _two(
        None,
        None,
        a_extra={rep: {p: 3_000}},
        axes=[
            [
                {
                    "name": tax,
                    "min": 1_000,
                    "max": 2_000,
                    "count": 2,
                    "period": "year:2023",
                }
            ]
        ],
    )
    s_yr_ax = SimulationBuilder().build_from_entities(
        tbs, tbs.preprocess_situation(sit_yr_ax)
    )
    k_yr = s_yr_ax.calculate("or_kicker", 2025)
    assert [float(k_yr[0]), float(k_yr[2])] == pytest.approx([197.26, 98.63], abs=0.05)

    # P1 #6: Plain dict / JSON round-trip of preprocessed situation preserves result
    pp_plain = tbs.preprocess_situation(
        _two({2023: 1_000}, None, a_extra={rep: {p: 1_000}})
    )
    for variant in (
        {**pp_plain, "tax_units": dict(pp_plain["tax_units"])},
        json.loads(json.dumps(pp_plain)),
    ):
        s_v = SimulationBuilder().build_from_entities(tbs, variant)
        assert float(s_v.calculate("or_kicker", 2025)[0]) == pytest.approx(
            0.0, abs=0.01
        )

    # P1 #7: Another filer's reported tax does not suppress unit A's public axis
    s_other_ax = Simulation(
        tax_benefit_system=tbs,
        situation=_two(
            {2024: 500, 2025: 3_000},
            {2025: 3_000},
            b_extra={rep: {2024: 800}},
            axes=[
                [
                    {
                        "name": tax,
                        "min": 1_000,
                        "max": 2_000,
                        "count": 2,
                        "period": 2024,
                        "index": 0,
                    }
                ]
            ],
        ),
    )
    k_oa = s_other_ax.calculate("or_kicker", 2025)
    assert [float(k_oa[0]), float(k_oa[2])] == pytest.approx([98.63, 197.26], abs=0.05)

    # P1 #8: Reported axis still detects conflict with public aggregate when B is present
    with pytest.raises(SituationParsingError):
        Simulation(
            tax_benefit_system=tbs,
            situation=_two(
                {p: 500},
                None,
                axes=[
                    [
                        {
                            "name": rep,
                            "min": 1_000,
                            "max": 2_000,
                            "count": 2,
                            "period": p,
                            "index": 0,
                        }
                    ]
                ],
            ),
        )

    # P1 #9: Builder reuse preserves dense public amounts needed for untouched years
    b_p9 = SimulationBuilder()
    b_p9.build_from_entities(
        tbs, _two({2023: 1_000}, {2023: 20}, a_extra={rep: {p: 1_000, 2023: 500}})
    )
    s_p9 = b_p9.build_from_entities(tbs, _two({2023: 200}, {2023: 200}))
    assert float(s_p9.calculate(tax, 2024)[0]) == pytest.approx(0.0, abs=0.01)

    # P1 #10: Builder reuse clears obsolete public aggregate ranks
    x_p = "month:2022-01:24"
    b_p10 = SimulationBuilder()
    b_p10.build_from_entities(tbs, _two({x_p: 2_000, p: 1_500}, None))
    s_p10 = b_p10.build_from_entities(tbs, _two({p: 1_500, x_p: 2_000}, None))
    assert float(s_p10.calculate("or_kicker", 2025)[0]) == pytest.approx(
        73.9725, abs=0.05
    )
