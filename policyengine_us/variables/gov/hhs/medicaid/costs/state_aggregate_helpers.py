"""Helper functions for aggregating person-level values by state and cost group.

This module provides shared aggregation logic used by:
- medicaid_slcsp_state_average_cost_index (state-average cost index)
- medicaid_slcsp_state_denominator (state allocation denominator)
- medicaid_slcsp_group_average_cost_index (state-by-cost-group average index)
"""

from policyengine_us.model_api import *


def sum_by_state(values, state):
    """Broadcast each person to the total of ``values`` within their state.

    Args:
        values: Person-level array to sum within each state.
        state: Person-level array of state codes, same length as ``values``.

    Returns:
        Array the same shape as ``values`` where each person holds the sum of
        ``values`` over everyone sharing their state code.
    """
    result = np.zeros_like(values, dtype=float)
    for state_code in np.unique(state):
        in_state = state == state_code
        result[in_state] = np.sum(values[in_state])
    return result


def sum_by_state_and_group(values, state, group):
    """Broadcast each person to the total of ``values`` within their (state, group) cell.

    Args:
        values: Person-level array to sum within each ``(state, group)`` cell.
        state: Person-level array of state codes, same length as ``values``.
        group: Person-level array of cost-group labels, same length as ``values``.

    Returns:
        Array the same shape as ``values`` where each person holds the sum of
        ``values`` over everyone sharing their ``(state, group)`` pair.
    """
    values_arr = np.asarray(values, dtype=float)
    if values_arr.size == 0:
        return np.zeros_like(values_arr, dtype=float)
    _, state_idx = np.unique(state, return_inverse=True)
    unique_groups, group_idx = np.unique(group, return_inverse=True)
    n_groups = max(len(unique_groups), 1)
    cell_idx = state_idx * n_groups + group_idx
    n_cells = int(cell_idx.max()) + 1
    cell_sums = np.bincount(cell_idx, weights=values_arr, minlength=n_cells)
    return cell_sums[cell_idx]
