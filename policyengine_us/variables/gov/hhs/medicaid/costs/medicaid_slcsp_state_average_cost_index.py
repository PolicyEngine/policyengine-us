from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.state_aggregate_helpers import (
    sum_by_state,
)


class medicaid_slcsp_state_average_cost_index(Variable):
    value_type = float
    entity = Person
    label = "Average Medicaid SLCSP cost index by state or household"
    unit = USD
    definition_period = YEAR

    def formula(person, period, parameters):
        cost_index = person("medicaid_slcsp_cost_index", period)
        weight = person("person_weight", period)
        positive_index = cost_index > 0
        included_weight = weight * positive_index
        weighted_index = weight * cost_index * positive_index

        if person.simulation.is_over_dataset:
            state = person.household("state_code_str", period)
            group_weight = sum_by_state(included_weight, state)
            group_cost_index = sum_by_state(weighted_index, state)
        else:
            household = person.simulation.populations["household"].members_entity_id
            # Group once and keep member order for the same floating-point sums.
            order = np.argsort(household, kind="stable")
            boundaries = np.flatnonzero(np.diff(household[order])) + 1
            group_weight = np.empty_like(included_weight, dtype=float)
            group_cost_index = np.empty_like(weighted_index, dtype=float)
            for members in np.split(order, boundaries):
                group_weight[members] = included_weight[members].sum()
                group_cost_index[members] = weighted_index[members].sum()

        # Use 1 when the positive indices have no net positive weight.
        return np.divide(
            group_cost_index,
            group_weight,
            out=np.ones_like(cost_index),
            where=group_weight > 0,
        )
