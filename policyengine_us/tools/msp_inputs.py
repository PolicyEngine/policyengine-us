"""Retain the source of dated MSP payments when Core divides annual inputs."""

from functools import wraps

from policyengine_core.holders import Holder
from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import MONTH, YEAR, period as to_period


MSP_PAYMENT_ALLOCATION = "msp_payment_was_allocated"


def _replaces_allocated_payment(holder, marker, month, branch_name):
    if marker is None or month.unit != MONTH or month.size != 1:
        return False
    marker_branch = marker._branch_storing(month, branch_name)
    if marker_branch is None:
        return False
    allocated = get_stored_input(marker, month, marker_branch)
    # Replay may restore a marker before restoring its corresponding payment.
    # A date supplied on a child branch can also override an inherited marker.
    return (
        allocated is not None
        and allocated.any()
        and (
            marker_branch != branch_name
            or get_stored_input(holder, month, branch_name) is not None
        )
    )


def install_msp_payment_allocation_tracking():
    # Situation builders and direct simulation writes share these holder methods.
    set_input = Holder.set_input
    if getattr(set_input, "_tracks_msp_payment_allocation", False):
        return
    delete_arrays = Holder.delete_arrays

    @wraps(set_input)
    def set_msp_input(holder, period, array, branch_name="default"):
        simulation = holder.simulation
        if (
            holder.variable.name != "msp"
            or holder.variable.definition_period != MONTH
            or holder.variable.is_neutralized
            or simulation is None
            or MSP_PAYMENT_ALLOCATION not in simulation.tax_benefit_system.variables
        ):
            return set_input(holder, period, array, branch_name)

        input_period = to_period(period)
        if input_period.unit == YEAR:
            # Core preserves months that already have a supplied value on this branch.
            unallocated_months = [
                month
                for month in input_period.get_subperiods(MONTH)
                if get_stored_input(holder, month, branch_name) is None
            ]
            result = set_input(holder, input_period, array, branch_name)
            for month in unallocated_months:
                payment = get_stored_input(holder, month, branch_name)
                if payment is not None:
                    allocated = payment > 0
                    if allocated.any():
                        marker = holder.population.get_holder(MSP_PAYMENT_ALLOCATION)
                        set_input(marker, month, allocated, branch_name)
            return result

        marker = holder.population._holders.get(MSP_PAYMENT_ALLOCATION)
        replaces_allocated_payment = _replaces_allocated_payment(
            holder, marker, input_period, branch_name
        )
        result = set_input(holder, input_period, array, branch_name)
        # An explicit monthly replacement establishes its date even when its amount
        # is unchanged.
        if replaces_allocated_payment:
            set_input(marker, input_period, marker.default_array(), branch_name)
        return result

    @wraps(delete_arrays)
    def delete_msp_input(holder, period=None, branch_name="default"):
        result = delete_arrays(holder, period, branch_name)
        if holder.variable.name == "msp":
            marker = holder.population._holders.get(MSP_PAYMENT_ALLOCATION)
            if marker is not None:
                delete_arrays(marker, period, branch_name)
        return result

    set_msp_input._tracks_msp_payment_allocation = True
    Holder.set_input = set_msp_input
    Holder.delete_arrays = delete_msp_input
