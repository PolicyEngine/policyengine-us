"""Keep reported Schedule A values separate from calculated defaults."""

from functools import wraps

import numpy as np
from policyengine_core.holders import Holder
from policyengine_core.periods import period as to_period


SCHEDULE_A_INPUT_ALIASES = {
    "state_and_local_sales_or_income_tax": "reported_state_and_local_sales_or_income_tax",
    "state_and_local_sales_tax_elected": "reported_state_and_local_sales_tax_election",
}
NO_REPORTED_TAX = np.finfo(np.float32).min.item()
NO_REPORTED_ELECTION = -1


def use_reported_schedule_a_inputs(situation, variables):
    # Rename inputs before the situation builder fills missing tax-unit rows
    # with the variable's default. The reported variables distinguish an
    # omitted row from an explicit zero amount or an income-tax election.
    aliases = {
        name: reported
        for name, reported in SCHEDULE_A_INPUT_ALIASES.items()
        if not variables[name].is_neutralized
    }
    returns = situation.get("tax_units")
    if isinstance(returns, dict):
        for tax_unit in returns.values():
            if isinstance(tax_unit, dict):
                for name, reported in aliases.items():
                    if name in tax_unit:
                        tax_unit[reported] = tax_unit.pop(name)
    for group in situation.get("axes") or []:
        for axis in group:
            if axis.get("name") in aliases:
                axis["name"] = aliases[axis["name"]]
    return situation


def install_schedule_a_input_aliases():
    # Flat situations, dataset columns and set_input all use Holder.set_input.
    # Store a real input on the reported holder so Core tracks dependencies
    # when a branch changes the amount or the election.
    write_input = Holder.set_input
    if getattr(write_input, "_schedule_a_input_aliases", False):
        return

    @wraps(write_input)
    def set_input(holder, period, array, branch_name="default"):
        reported = SCHEDULE_A_INPUT_ALIASES.get(holder.variable.name)
        simulation = holder.simulation
        if (
            reported is None
            or holder.variable.is_neutralized
            or not getattr(
                getattr(simulation, "tax_benefit_system", None),
                "_schedule_a_input_aliases",
                False,
            )
        ):
            return write_input(holder, period, array, branch_name)

        period = to_period(period)
        reported_holder = simulation.get_holder(reported)
        if simulation.parent_branch is None:
            # Core invalidates dependencies on branches. Give late root inputs
            # the same behavior when a calculation has read this input.
            since = simulation._get_store_history().earliest_dependency(
                reported, period
            )
            if since is not None and not reported_holder._input_unchanged(
                period, array, branch_name
            ):
                simulation._drop_computed(since)
        result = reported_holder.set_input(period, array, branch_name)
        input_variables = getattr(simulation, "input_variables", None)
        if input_variables is not None and reported not in input_variables:
            simulation.input_variables = [*input_variables, reported]
        return result

    set_input._schedule_a_input_aliases = True
    Holder.set_input = set_input
