from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.state_aggregate_helpers import (
    sum_by_state_and_group,
)


def _baseline_simulation(simulation):
    """Return the baseline simulation for any reform branch, or None on baseline.

    Handles both constructor reforms (``Simulation(reform=...)``, which exposes
    ``simulation.baseline``) and cloned named branches created via
    ``get_branch(..., clone_system=True)`` followed by ``apply_reform`` (which
    sets ``parent_branch`` rather than ``baseline``).
    """
    if simulation.branch_name == "baseline":
        return None
    if simulation.baseline is not None:
        return simulation.baseline
    parent = getattr(simulation, "parent_branch", None)
    if parent is None:
        return None
    seen = {id(simulation)}
    while parent is not None and id(parent) not in seen:
        seen.add(id(parent))
        if parent.baseline is not None and parent.branch_name != "baseline":
            return parent.baseline
        next_parent = getattr(parent, "parent_branch", None)
        if next_parent is None or id(next_parent) in seen:
            return parent
        parent = next_parent
    return None


class medicaid_slcsp_relative_cost_index(Variable):
    value_type = float
    entity = Person
    label = "Medicaid relative SLCSP cost index within state and valuation cell"
    unit = "/1"
    definition_period = YEAR
    documentation = (
        "Within-(state, valuation cell) relative SLCSP cost index used by "
        "medicaid_cost_if_enrolled to allocate each state-by-cell MACPAC/MedPAC "
        "per-enrollee anchor across ages and rating areas. In dataset baseline "
        "mode, equals raw medicaid_slcsp_cost_index divided by the baseline "
        "enrollment-weighted mean of positive-index enrollees in the same "
        "(state, valuation cell), with 1.0 assigned whenever a person's raw "
        "medicaid_slcsp_cost_index is zero or the baseline cell has no "
        "positive-index enrollees. Because zero-index enrollees are excluded "
        "from the cell mean and receive 1.0, the enrollment-weighted mean of "
        "this index within every non-empty cell is identically 1.0 without "
        "reading the weight-dependent medicaid_slcsp_state_average_cost_index "
        "fallback. On reform branches (both constructor reforms via "
        "simulation.baseline and named get_branch clones via parent_branch), "
        "returns the frozen baseline array so neither enrollment-sensitive "
        "family-tier numerators (NY/VT) nor cell-mean denominators drift under "
        "eligibility reforms. Storing this single variable on a dataset makes "
        "medicaid_cost_if_enrolled strictly household-local and linear in "
        "weights (#8669). Outside dataset mode, returns 1.0 for every person, "
        "preserving household isolation (#10835)."
    )

    def formula(person, period, parameters):
        simulation = person.simulation
        if not simulation.is_over_dataset:
            return np.ones(person.count, dtype=float)

        baseline_sim = _baseline_simulation(simulation)
        if baseline_sim is not None:
            baseline_person = baseline_sim.populations["person"]
            return baseline_person("medicaid_slcsp_relative_cost_index", period)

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
            where=(cell_average > 0) & positive,
        )
