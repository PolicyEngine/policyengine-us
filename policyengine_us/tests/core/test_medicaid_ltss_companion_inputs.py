"""Regression tests for LTSS companion inputs."""

import numpy as np
import pytest

from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_us import Simulation
from policyengine_us.system import system

JULY = "2026-07"
JUNE = "2026-06"
COUNTABLE = "medicaid_ltss_countable_income"
SOURCES = [
    COUNTABLE,
    "medicaid_ltss_gross_earned_income",
    "medicaid_ltss_gross_unearned_income",
]


def _situation(*rows):
    people = {f"p{i}": {"age": {2026: 75}, **row} for i, row in enumerate(rows)}
    return {
        "people": people,
        "marital_units": {p: {"members": [p]} for p in people},
        "households": {p: {"members": [p], "state_code": {2026: "RI"}} for p in people},
    }


@pytest.mark.parametrize(
    "source",
    [
        COUNTABLE,
        "medicaid_ltss_gross_earned_income",
        "medicaid_ltss_gross_unearned_income",
    ],
)
def test_item_1_equivalent_keys_merge_across_people(source):
    companion = source + "_override"
    simulation = Simulation(
        situation=_situation(
            {source: {JULY: 2_000}},
            {companion: {"month:2026-07": 6_000}},
        )
    )
    assert simulation.calculate(companion, JULY).tolist() == [2_000, 6_000]


@pytest.mark.parametrize(
    "source",
    [
        COUNTABLE,
        "medicaid_ltss_gross_earned_income",
        "medicaid_ltss_gross_unearned_income",
    ],
)
def test_item_1_later_equivalent_key_clears_residual(source):
    companion = source + "_override"
    simulation = Simulation(
        situation=_situation({companion: {JULY: 131_072.02, "month:2026-07": 2_982}})
    )
    assert simulation.calculate(companion, JULY).tolist() == [2_982]
    residual = simulation.calculate(companion + "_precision_residual", JULY)
    assert residual.tolist() == [0]


def test_item_2_dense_source_write_preserves_both_axis_cells():
    companion = COUNTABLE + "_override"
    situation = _situation({companion: {JULY: 6_000}}, {COUNTABLE: {JULY: 2_000}})
    situation["axes"] = [[dict(name="age", min=75, max=76, count=2, period="2026")]]
    simulation = Simulation(situation=situation)
    simulation.set_input(COUNTABLE, JULY, [500, 2_000, 500, 2_000])
    assert simulation.calculate(companion, JULY).tolist() == [
        6_000,
        2_000,
        6_000,
        2_000,
    ]


def test_item_2_dense_source_write_uses_direct_builder_default():
    companion = COUNTABLE + "_override"
    builder = SimulationBuilder()
    builder.default_period = JULY
    simulation = builder.build_from_entities(system, _situation({companion: 6_000}))
    simulation.set_input(COUNTABLE, JULY, np.array([500]))
    assert simulation.calculate(companion, JULY).tolist() == [6_000]


def test_item_2_dense_source_write_preserves_explicit_companion_axis():
    companion = COUNTABLE + "_override"
    situation = _situation({}, {COUNTABLE: {JULY: 2_000}})
    situation["axes"] = [
        [dict(name=companion, min=6_000, max=7_000, count=2, period=JULY)]
    ]
    simulation = Simulation(situation=situation)
    simulation.set_input(COUNTABLE, JULY, [500, 2_000, 500, 2_000])
    assert simulation.calculate(companion, JULY).tolist() == [
        6_000,
        2_000,
        7_000,
        2_000,
    ]


def test_item_3_equal_write_becomes_explicit():
    companion = COUNTABLE + "_override"
    simulation = Simulation(situation=_situation({COUNTABLE: {JULY: 2_000}}))
    simulation.set_input(companion, JULY, [2_000])
    simulation.set_input(COUNTABLE, JULY, [500])
    assert simulation.calculate(companion, JULY).tolist() == [2_000]


def test_item_3_child_preserves_parent_runtime_override():
    companion = COUNTABLE + "_override"
    parent = Simulation(situation=_situation({COUNTABLE: {JULY: 2_000}}))
    parent.set_input(companion, JULY, [6_000])
    child = parent.get_branch("ltss_child")
    child.set_input(COUNTABLE, JULY, [500])
    assert child.calculate(companion, JULY).tolist() == [6_000]
    assert parent.calculate(companion, JULY).tolist() == [6_000]


def test_item_3_clone_companion_mask_is_independent():
    companion = COUNTABLE + "_override"
    original = Simulation(situation=_situation({COUNTABLE: {JULY: 2_000}}))
    original.set_input(companion, JUNE, [6_000])
    clone = original.clone()
    clone.set_input(companion, JULY, [6_000])
    original.set_input(COUNTABLE, JULY, [500])
    assert original.calculate(companion, JULY).tolist() == [500]
    assert clone.calculate(companion, JULY).tolist() == [6_000]


def test_item_3_delete_companion_clears_runtime_mask():
    companion = COUNTABLE + "_override"
    simulation = Simulation(situation=_situation({COUNTABLE: {JULY: 2_000}}))
    simulation.set_input(companion, JULY, [6_000])
    simulation.get_holder(companion).delete_arrays(JULY)
    simulation.set_input(COUNTABLE, JULY, [500])
    simulation.set_input(COUNTABLE, JULY, [700])
    assert simulation.calculate(companion, JULY).tolist() == [700]


def test_item_3_delete_source_preserves_explicit_value_and_cents():
    companion = COUNTABLE + "_override"
    simulation = Simulation(
        situation=_situation(
            {companion: {JULY: 131_072.02}},
            {COUNTABLE: {JULY: 2_000}},
        )
    )
    simulation.set_input(COUNTABLE, JULY, [500, 2_000])
    simulation.get_holder(COUNTABLE).delete_arrays(JULY)
    values = simulation.calculate(companion, JULY).tolist()
    residuals = simulation.calculate(companion + "_precision_residual", JULY).tolist()
    assert (values, residuals) == ([131_072.015625, -1], pytest.approx([0.004375, 0]))


def test_item_3_equal_child_write_preserves_local_provenance():
    companion = COUNTABLE + "_override"
    parent = Simulation(situation=_situation({companion: {JULY: 6_000}}))
    child = parent.get_branch("ltss_child")
    child.set_input(companion, JULY, [6_000])
    child.set_input(COUNTABLE, JULY, [500])
    assert child.calculate(companion, JULY).tolist() == [6_000]


def test_item_3_delete_situation_companion_clears_explicit_row():
    companion = COUNTABLE + "_override"
    simulation = Simulation(
        situation=_situation({companion: {JULY: 6_000}}, {COUNTABLE: {JULY: 2_000}})
    )
    simulation.get_holder(companion).delete_arrays(JULY)
    simulation.set_input(COUNTABLE, JULY, [500, 2_000])
    simulation.set_input(COUNTABLE, JULY, [700, 2_000])
    assert simulation.calculate(companion, JULY).tolist() == [700, 2_000]


@pytest.mark.parametrize("source", SOURCES)
def test_item_3_deleting_child_source_restores_inherited_rows(source):
    companion = source + "_override"
    parent = Simulation(
        situation=_situation({companion: {JULY: 6_000}}, {source: {JULY: 2_000}})
    )
    child = parent.get_branch("ltss_child")
    child.set_input(source, JULY, [500, 1_000])
    assert child.calculate(companion, JULY).tolist() == [6_000, 1_000]
    child.get_holder(source).delete_arrays(JULY, branch_name=child.branch_name)
    assert child.calculate(companion, JULY).tolist() == [6_000, 2_000]
    assert parent.calculate(companion, JULY).tolist() == [6_000, 2_000]


@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize(
    "amount, stored, residual",
    [(2_000, 2_000, 0), (131_072.02, 131_072.015625, 0.004375)],
)
def test_item_3_equal_source_write_refills_deleted_companion(
    source, amount, stored, residual
):
    companion = source + "_override"
    simulation = Simulation(situation=_situation({}))
    simulation.set_input(source, JULY, [amount])
    simulation.set_input(companion, JULY, [6_000])
    simulation.get_holder(companion).delete_arrays(JULY)
    simulation.set_input(source, JULY, [amount])
    values = simulation.calculate(companion, JULY).tolist()
    residuals = simulation.calculate(companion + "_precision_residual", JULY).tolist()
    assert (values, residuals) == ([stored], pytest.approx([residual]))


def test_item_3_clone_copies_companion_mask_arrays():
    companion = COUNTABLE + "_override"
    original = Simulation(situation=_situation({COUNTABLE: {JULY: 2_000}}))
    original.set_input(companion, JULY, [6_000])
    clone = original.clone()
    masks = original._ltss_explicit_companion_override_masks
    clone_masks = clone._ltss_explicit_companion_override_masks
    assert clone_masks.keys() == masks.keys()
    for key, mask in masks.items():
        assert clone_masks[key].tolist() == mask.tolist()
        assert not np.shares_memory(clone_masks[key], mask)


@pytest.mark.parametrize("source", SOURCES)
def test_item_3_equal_child_source_replay_rebuilds_companion_cents(source):
    companion = source + "_override"
    parent = Simulation(situation=_situation({companion: {JULY: 6_000}}, {}))
    parent.set_input(source, JULY, [500, 131_072.01])
    child = parent.get_branch("ltss_child")
    child.set_input(source, JULY, [500, 131_072.02])
    child.get_holder(companion).delete_arrays(JULY, branch_name=child.branch_name)
    child.set_input(source, JULY, [500, 131_072.02])
    values = child.calculate(companion, JULY).tolist()
    residuals = child.calculate(companion + "_precision_residual", JULY).tolist()
    assert (values, residuals) == (
        [6_000, 131_072.015625],
        pytest.approx([0, 0.004375]),
    )


def test_item_3_child_source_delete_and_purge_keep_child_cents():
    companion = COUNTABLE + "_override"
    precision = companion + "_precision_residual"
    parent = Simulation(
        situation=_situation(
            {companion: {JULY: 131_072.02}},
            {COUNTABLE: {JULY: 2_000}},
        )
    )

    def child_with_local_cents(name):
        child = parent.get_branch(name)
        child.set_input(COUNTABLE, JULY, [500, 1_000])
        child.set_input(precision, JULY, [-0.005625, 0])
        return child

    def companion_rows(simulation):
        values = simulation.calculate(companion, JULY).tolist()
        residuals = simulation.calculate(precision, JULY).tolist()
        return values, residuals

    named = child_with_local_cents("ltss_named_delete")
    named.get_holder(COUNTABLE).delete_arrays(JULY, branch_name=named.branch_name)
    assert companion_rows(named) == (
        [131_072.015625, 2_000],
        pytest.approx([-0.005625, 0]),
    )
    purged = child_with_local_cents("ltss_purge")
    purged.delete_arrays(COUNTABLE, JULY)
    assert companion_rows(purged) == (
        [131_072.015625, -1],
        pytest.approx([-0.005625, 0]),
    )
    assert companion_rows(parent) == (
        [131_072.015625, 2_000],
        pytest.approx([0.004375, 0]),
    )
