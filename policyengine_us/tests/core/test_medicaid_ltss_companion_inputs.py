"""Regression tests for LTSS companion inputs."""

import numpy as np
import pytest

from policyengine_core.holders import Holder
from policyengine_core.reforms import Reform
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.variables import Variable
from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_us.tools import ltss_mn_inputs

JULY = "2026-07"
JUNE = "2026-06"
AUGUST = "2026-08"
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


def _variable_reform(name, **attributes):
    variable = type(name, (Variable,), attributes)

    class reform(Reform):
        def apply(self):
            self.update_variable(variable)

    return reform


def _cents_formula(person, period, parameters):
    return 0.01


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


@pytest.mark.parametrize("source", SOURCES)
def test_item_3_equal_source_replay_ignores_cached_residual_formula(source):
    precision = source + "_override_precision_residual"
    cold = Simulation(
        situation=_situation({}),
        reform=_variable_reform(precision, formula=_cents_formula),
    )
    cold.set_input(source, JULY, [2_000])
    cold.get_holder(precision).delete_arrays(JULY)
    warm = cold.clone()
    assert warm.calculate(precision, JULY).tolist() == pytest.approx([0.01])
    for simulation in (cold, warm):
        simulation.set_input(source, JULY, [2_000])
        residuals = simulation.calculate(precision, JULY).tolist()
        assert residuals == pytest.approx([0.01])


def test_item_3_equal_holder_replay_with_ended_companion_residual_is_noop(
    monkeypatch,
):
    companion = COUNTABLE + "_override"
    precision = companion + "_precision_residual"
    simulation = Simulation(
        situation=_situation({}),
        reform=_variable_reform(precision, end="2026-06-30"),
    )
    source = simulation.get_holder(COUNTABLE)
    source.set_input(JULY, [131_072.02])
    simulation.calculate(precision, JUNE)
    writes = []
    invalidations = []
    store = Holder._set
    invalidate = ltss_mn_inputs._invalidate_ltss_dependents

    def counted_store(holder, *args, **kwargs):
        if holder.variable.name in (companion, precision):
            writes.append(holder.variable.name)
        return store(holder, *args, **kwargs)

    def counted_invalidation(*args, **kwargs):
        invalidations.append(kwargs.get("trigger_var"))
        return invalidate(*args, **kwargs)

    monkeypatch.setattr(Holder, "_set", counted_store)
    monkeypatch.setattr(
        ltss_mn_inputs, "_invalidate_ltss_dependents", counted_invalidation
    )
    source.set_input(JULY, [131_072.02])
    assert (writes, invalidations) == ([], [])
    values = simulation.calculate(companion, JULY).tolist()
    residuals = simulation.calculate(precision, JULY).tolist()
    assert (values, residuals) == ([131_072.015625], [0])
    writes.clear()
    invalidations.clear()
    source.set_input(JULY, [131_072.5])
    assert companion in writes and invalidations


def test_item_3_source_write_clears_residual_ended_after_input():
    companion = COUNTABLE + "_override"
    precision = companion + "_precision_residual"

    def rows(simulation):
        values = simulation.calculate(companion, JULY).tolist()
        residuals = simulation.calculate(precision, JULY).tolist()
        return values, residuals

    def rows_after_changed_writes(situation, live, changed):
        parent = Simulation(situation=situation)
        parent.set_input(COUNTABLE, JULY, live)
        parent.apply_reform(_variable_reform(precision, end="2026-06-30"))
        holder = parent.get_holder(precision)
        assert holder._is_input(JULY, "default")
        # The child stores no residual of its own before this write, so it
        # reads the parent's.
        child = parent.get_branch("ltss_ended_residual_child")
        child.set_input(COUNTABLE, JULY, changed)
        child_rows = rows(child)
        parent_rows = rows(parent)
        parent.set_input(COUNTABLE, JULY, changed)
        stored = holder._is_input(JULY, "default")
        return child_rows, parent_rows, (*rows(parent), stored)

    assert rows_after_changed_writes(_situation({}), [131_072.02], [131_072.5]) == (
        ([131_072.5], [0]),
        ([131_072.015625], pytest.approx([0.004375])),
        ([131_072.5], [0], True),
    )
    assert rows_after_changed_writes(
        _situation({companion: {JULY: 131_072.02}}, {COUNTABLE: {JULY: 2_000}}),
        [500, 131_072.02],
        [500, 2_000],
    ) == (
        ([131_072.015625, 2_000], pytest.approx([0.004375, 0])),
        ([131_072.015625, 131_072.015625], pytest.approx([0.004375, 0.004375])),
        ([131_072.015625, 2_000], pytest.approx([0.004375, 0]), True),
    )


def test_item_3_source_write_clears_carried_ended_residual():
    companion = COUNTABLE + "_override"
    precision = companion + "_precision_residual"
    simulation = Simulation(
        situation=_situation({companion: {JUNE: 131_072.02}}),
        reform=_variable_reform(precision, end="2026-06-30"),
    )
    # Without a July residual input, July would carry June's.
    simulation.set_input(COUNTABLE, JULY, [131_072.5])
    rows = [
        (
            simulation.calculate(companion, month).tolist(),
            simulation.calculate(precision, month).tolist(),
        )
        for month in (JUNE, JULY)
    ]
    assert rows == [
        ([131_072.015625], pytest.approx([0.004375])),
        ([131_072.5], [0]),
    ]


def test_item_3_earlier_month_written_later_leaves_ended_residual_zero():
    companion = COUNTABLE + "_override"
    precision = companion + "_precision_residual"
    simulation = Simulation(
        situation=_situation({}),
        reform=_variable_reform(precision, end="2026-06-30"),
    )
    simulation.set_input(COUNTABLE, JULY, [131_072.5])
    # A June write after the July write must not carry June's cents into July.
    simulation.set_input(COUNTABLE, JUNE, [131_072.02])
    rows = [
        (
            simulation.calculate(companion, month).tolist(),
            simulation.calculate(precision, month).tolist(),
        )
        for month in (JUNE, JULY)
    ]
    assert rows == [
        ([131_072.015625], pytest.approx([0.004375])),
        ([131_072.5], [0]),
    ]


def test_item_3_named_root_source_delete_ignores_child_source_cache():
    companion = COUNTABLE + "_override"
    precision = companion + "_precision_residual"
    parent = Simulation(
        situation=_situation(
            {companion: {JULY: 131_072.02}},
            {COUNTABLE: {JULY: 2_000}},
        )
    )

    def rows_after_root_delete(cache):
        child = parent.get_branch(f"ltss_root_delete_{cache}")
        child.set_input(COUNTABLE, JULY, [500, 1_000])
        child.set_input(precision, JULY, [-0.005625, 0])
        source = child.get_holder(COUNTABLE)
        source.delete_arrays(JULY, branch_name=child.branch_name)
        if cache == "derived":
            # Stores [500, 1000] on the child's own key, marked derived.
            source.put_in_cache(
                np.array([500.0, 1_000.0]), JULY, child.branch_name, derived=True
            )
        elif cache == "carried":
            # Stores [500, 1000] on the child's own key with the carry-over
            # mark.
            source.put_in_cache(np.array([500.0, 1_000.0]), JULY, child.branch_name)
        if cache != "cold":
            assert source.get_array(JULY, child.branch_name).tolist() == [500, 1_000]
            assert not source._is_input(JULY, child.branch_name)
        source.delete_arrays(JULY, branch_name="default")
        values = child.calculate(companion, JULY).tolist()
        residuals = child.calculate(precision, JULY).tolist()
        return values, residuals

    expected = ([131_072.015625, -1], pytest.approx([-0.005625, 0]))
    for cache in ("cold", "derived", "carried"):
        assert rows_after_root_delete(cache) == expected
    values = parent.calculate(companion, JULY).tolist()
    residuals = parent.calculate(precision, JULY).tolist()
    assert (values, residuals) == (
        [131_072.015625, 2_000],
        pytest.approx([0.004375, 0]),
    )


def test_item_3_named_root_source_delete_keeps_middle_branch_months():
    companion = COUNTABLE + "_override"
    precision = companion + "_precision_residual"
    months = (JULY, AUGUST)
    root = Simulation(
        situation=_situation(
            {companion: {month: 131_072.02 for month in months}},
            {COUNTABLE: {month: 2_000 for month in months}},
        )
    )

    def leaf_rows_after_root_delete(name, fork):
        middle = root.get_branch(f"ltss_middle_{name}")
        for month in months:
            middle.set_input(COUNTABLE, month, [500, 1_200])
            middle.set_input(precision, month, [-0.005625, 0])
        middle.get_holder(COUNTABLE).delete_arrays(
            AUGUST, branch_name=middle.branch_name
        )
        above = middle.get_branch(f"ltss_fork_{name}") if fork else middle
        leaf = above.get_branch(f"ltss_leaf_{name}")
        source = leaf.get_holder(COUNTABLE)
        for month in months:
            leaf.set_input(COUNTABLE, month, [500, 1_000])
            leaf.set_input(precision, month, [0.004375, 0])
            source.delete_arrays(month, branch_name=leaf.branch_name)
        for month in months:
            source.delete_arrays(month, branch_name="default")
        return [
            (
                leaf.calculate(companion, month).tolist(),
                leaf.calculate(precision, month).tolist(),
            )
            for month in months
        ]

    expected = [
        ([131_072.015625, 1_200], pytest.approx([0.004375, 0])),
        ([131_072.015625, -1], pytest.approx([0.004375, 0])),
    ]
    assert leaf_rows_after_root_delete("direct", fork=False) == expected
    assert leaf_rows_after_root_delete("forked", fork=True) == expected
