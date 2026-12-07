from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.state_aggregate_helpers import (
    sum_by_state_and_group,
)


class medicaid_slcsp_group_average_cost_index(Variable):
    value_type = float
    entity = Person
    label = "Baseline average Medicaid SLCSP cost index by state and cost group"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Baseline enrollment-weighted mean of medicaid_slcsp_cost_index_filled "
        "within each (state, medicaid_cost_group) cell. Used by "
        "medicaid_cost_if_enrolled to normalize within-group SLCSP variation "
        "so that each cell's weighted mean recovers its MACPAC/MedPAC "
        "per-enrollee anchor while keeping per-person costs linear in "
        "weights when stored on a dataset and frozen across policy reforms. "
        "Outside dataset mode, returns the person's own filled SLCSP index so "
        "the normalized ratio is identically 1.0 and single-household "
        "valuations remain completely isolated."
    )

    def formula(person, period, parameters):
        simulation = person.simulation
        if not simulation.is_over_dataset:
            return person("medicaid_slcsp_cost_index_filled", period)

        if simulation.baseline is not None and simulation.branch_name != "baseline":
            baseline_person = simulation.baseline.populations["person"]
            return baseline_person("medicaid_slcsp_group_average_cost_index", period)

        state = person.household("state_code_str", period)
        group = person("medicaid_cost_group", period).decode_to_str()
        cost_index = person("medicaid_slcsp_cost_index_filled", period)
        weight = person("person_weight", period)
        enrolled = person("medicaid_enrolled", period)
        enrolled_weight = weight * enrolled
        group_weight = sum_by_state_and_group(enrolled_weight, state, group)
        group_cost_index = sum_by_state_and_group(
            enrolled_weight * cost_index, state, group
        )

        # Fall back to the person's own filled index (yielding a normalized
        # ratio of 1.0) when a (state, cost_group) cell has no baseline
        # enrollees, such as ADULT_OTHER in a non-expansion state before an
        # expansion reform.
        return np.divide(
            group_cost_index,
            group_weight,
            out=cost_index.astype(float, copy=True),
            where=group_weight > 0,
        )
