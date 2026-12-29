from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.state_aggregate_helpers import (
    sum_by_state_and_group,
)


def _baseline_simulation(simulation):
    """Return the baseline simulation for any reform branch, or None on baseline.

    Handles both constructor reforms (``Simulation(reform=...)``, which
    compare with current law and read it from
    ``current_law_simulation()``) and named branches created via
    ``get_branch(..., clone_system=True)`` followed by ``apply_reform`` (even
    if the branch is named ``"baseline"``), while never recursing from a
    constructor reform's own current-law copy back to its owner.
    """
    parent = getattr(simulation, "parent_branch", None)
    # A constructor reform's current-law copy is its parent's
    # current_law_simulation().
    if (
        parent is not None
        and parent.compares_with_current_law
        and parent.current_law_simulation() is simulation
    ):
        return None
    if simulation.compares_with_current_law:
        return simulation.current_law_simulation()
    if parent is None:
        return None
    seen = {id(simulation)}
    while parent is not None and id(parent) not in seen:
        seen.add(id(parent))
        if parent.compares_with_current_law:
            parent_base = parent.current_law_simulation()
            if parent_base is not simulation:
                return parent_base
        next_parent = getattr(parent, "parent_branch", None)
        if next_parent is None or id(next_parent) in seen:
            return parent
        parent = next_parent
    return None


def _baseline_person_value(baseline_sim, simulation, variable_name, period):
    """Read a person value without mistaking a nested branch for its root."""
    baseline_person = baseline_sim.populations["person"]
    # With tracing enabled a nested branch can reuse the root's name and
    # tracer. Isolate a cold read so Core can distinguish the two frames.
    shares_branch_frame = (
        baseline_sim.tracer is simulation.tracer
        and baseline_sim.branch_name == simulation.branch_name
        and baseline_sim.get_array(variable_name, period) is None
    )
    if not shares_branch_frame:
        return baseline_person(variable_name, period)
    saved_tracer = baseline_sim.tracer
    baseline_sim.tracer = type(saved_tracer)()
    try:
        return baseline_person(variable_name, period)
    finally:
        baseline_sim.tracer = saved_tracer


def _align_baseline_values(
    baseline_sim, simulation, baseline_values, *, unmatched=None
):
    """Align baseline person values to ``simulation``, handling subsampled branches."""
    base_ids = np.asarray(baseline_sim.populations["person"].ids)
    branch_ids = np.asarray(simulation.populations["person"].ids)
    if baseline_values.shape == (len(branch_ids),) and np.array_equal(
        base_ids, branch_ids
    ):
        return np.array(baseline_values, copy=True)
    if len(base_ids) != len(baseline_values):
        return None
    unique_ids, unique_indices = np.unique(base_ids, return_index=True)
    if len(unique_ids) != len(base_ids):
        return None
    if len(base_ids) == 0 and unmatched is not None:
        return np.full(len(branch_ids), unmatched, dtype=baseline_values.dtype)
    if len(branch_ids) == 0:
        return np.empty(0, dtype=baseline_values.dtype)
    pos = np.searchsorted(unique_ids, branch_ids)
    in_bounds = pos < len(unique_ids)
    matched = in_bounds & (unique_ids[np.where(in_bounds, pos, 0)] == branch_ids)
    if not np.all(matched):
        # An unknown ID gives no evidence of buy-in eligibility. Keep the
        # index caller’s all-or-nothing fallback unless a default is supplied.
        if unmatched is not None:
            aligned = np.full(len(branch_ids), unmatched, dtype=baseline_values.dtype)
            aligned[matched] = baseline_values[unique_indices[pos[matched]]]
            return aligned
        return None
    return baseline_values[unique_indices[pos]]


class medicaid_slcsp_relative_cost_index(Variable):
    value_type = float
    entity = Person
    label = "Medicaid relative SLCSP cost index within state and valuation cell"
    unit = "/1"
    definition_period = YEAR
    current_law_read = True
    documentation = (
        "Within-(state, valuation cell) relative SLCSP cost index used by "
        "medicaid_cost_if_enrolled to allocate each state-by-cell MACPAC/MedPAC "
        "per-enrollee anchor across ages and rating areas. Equals 1.0 for "
        "everyone in the DISABLED valuation cell (medicaid_cost_group DISABLED "
        "without Medicare) on the baseline: Marketplace "
        "premiums rise with age in most states and follow family tiers in New "
        "York and Vermont, and nothing in the sources for that cell's anchor "
        "says its enrollees' costs follow either pattern. For every other "
        "cell in dataset baseline mode, equals raw medicaid_slcsp_cost_index "
        "divided by the baseline "
        "enrollment-weighted mean of positive-index enrollees in the same "
        "(state, valuation cell), with 1.0 assigned whenever a person's raw "
        "medicaid_slcsp_cost_index is zero or the baseline cell has no "
        "positive-index enrollees. Because zero-index enrollees are excluded "
        "from the cell mean and receive 1.0, the enrollment-weighted mean of "
        "this index within every non-empty cell is identically 1.0 without "
        "reading the weight-dependent medicaid_slcsp_state_average_cost_index "
        "fallback. On reform branches (both constructor reforms, which compare "
        "with current law, and named get_branch clones via parent_branch, "
        "including subsampled branches aligned by person_id), returns the "
        "frozen baseline array so neither enrollment-sensitive family-tier "
        "numerators (NY/VT) nor cell-mean denominators drift under eligibility "
        "reforms. Someone who leaves the DISABLED cell under a reform keeps "
        "their baseline value: 1.0, unless an older index was supplied. "
        "Someone who enters it keeps their baseline value here, but "
        "medicaid_cost_if_enrolled prices everyone in that cell at 1.0. "
        "Storing this single variable on a dataset makes "
        "medicaid_cost_if_enrolled strictly household-local and linear in "
        "weights (#8669). For the same reason an older stored index can't "
        "reprice the DISABLED cell. An index stored before "
        "that cell became flat (#12744) must still be recomputed on the full "
        "dataset and stored again, because the other cells' members and means "
        "changed too. Outside dataset mode, "
        "returns 1.0 for every person, preserving household isolation (#10835)."
    )

    def formula(person, period, parameters):
        simulation = person.simulation
        if not simulation.is_over_dataset:
            return np.ones(person.count, dtype=float)

        if simulation.compares_with_current_law:
            supplied = simulation.supplied_current_law_value(
                "medicaid_slcsp_relative_cost_index", period
            )
            if supplied is not None:
                # Core's supplied array is not writable: return a copy, as
                # _align_baseline_values does.
                return np.array(supplied, copy=True)

        baseline_sim = _baseline_simulation(simulation)
        if baseline_sim is not None:
            baseline_values = _baseline_person_value(
                baseline_sim, simulation, "medicaid_slcsp_relative_cost_index", period
            )
            aligned = _align_baseline_values(baseline_sim, simulation, baseline_values)
            if aligned is not None:
                return aligned

        state = person.household("state_code_str", period)
        cost_group = person("medicaid_cost_group", period)
        groups = cost_group.possible_values
        is_any_ltss = (cost_group == groups.LTSS) | (cost_group == groups.HCBS_LTSS)
        is_dual_non_ltss = ~is_any_ltss & person("medicare_enrolled", period)
        cell = np.where(
            is_dual_non_ltss,
            "MEDICARE_DUAL_NON_LTSS",
            cost_group.decode_to_str(),
        )

        # Read raw medicaid_slcsp_cost_index directly so zero-index enrollees
        # receive 1.0 without depending on weight-sensitive state averages.
        cost_index = person("medicaid_slcsp_cost_index", period)
        positive = cost_index > 0
        weight = person("person_weight", period)
        enrolled = person("medicaid_enrolled", period)
        positive_enrolled_weight = weight * enrolled * positive

        cell_weight = sum_by_state_and_group(positive_enrolled_weight, state, cell)
        cell_cost_index = sum_by_state_and_group(
            positive_enrolled_weight * cost_index, state, cell
        )
        cell_average = np.divide(
            cell_cost_index,
            cell_weight,
            out=np.zeros_like(cost_index, dtype=float),
            where=cell_weight > 0,
        )
        return np.divide(
            cost_index,
            cell_average,
            out=np.ones_like(cost_index, dtype=float),
            where=(cell_average > 0) & positive & (cell != "DISABLED"),
        )
