"""Retain SSI and MSP payment dates for Extra Help carryover."""

from functools import wraps

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.holders import Holder
from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import DAY, MONTH, YEAR, period as to_period


_PAYMENT_ALLOCATION_MARKERS = {
    "msp": "msp_payment_was_allocated",
    "ssi": "ssi_payment_was_allocated",
}
_PAYMENT_DATE_MARKERS = {"msp": "msp_payment_was_dated"}


def payment_allocation(person, month, payment_name):
    """Read the annual-allocation marker from the payment's branch."""
    return _payment_marker(
        person, month, payment_name, _PAYMENT_ALLOCATION_MARKERS[payment_name]
    )


def payment_entered_for_month(person, month, payment_name):
    """Read who entered a payment for this month, or None if that isn't recorded.

    When one person enters a yearly total and another enters a month, Core can
    store the second person's amount in later months too, as if they had entered
    it there. The amount alone doesn't show the difference.
    """
    return _payment_marker(
        person, month, payment_name, _PAYMENT_DATE_MARKERS[payment_name]
    )


def _payment_marker(person, month, payment_name, marker_name):
    simulation = person.simulation
    marker = simulation.get_holder(marker_name)
    # Track this read even when no marker exists. An explicit payment can change
    # the marker without changing the dollar amount.
    marker._record_store(month, next_sequence_number())
    payment_holder = simulation.get_holder(payment_name)
    payment_branch = payment_holder._branch_storing(month, simulation.branch_name)
    if payment_branch is None:
        return None

    abolished = simulation.tax_benefit_system.parameters(month).gov.abolitions
    if marker.variable.is_neutralized or (
        marker_name in abolished and abolished[marker_name]
    ):
        return None
    return get_stored_input(marker, month, payment_branch)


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


def _date_marker(holder):
    """Get the marker for payments entered by month, if the payment has one."""
    marker_name = _PAYMENT_DATE_MARKERS.get(holder.variable.name)
    if (
        marker_name is None
        or marker_name not in holder.simulation.tax_benefit_system.variables
    ):
        return None
    return holder.population.get_holder(marker_name)


def _input_period(period):
    """Read a date such as 2025-07-01 as its month, as Core does for a monthly input."""
    period = to_period(period)
    if period.unit == DAY and period.size == 1 and period.start.day == 1:
        return period.start.period(MONTH)
    return period


def _months_to_record(holder, marker, input_period, branch_name):
    """List the months whose record this monthly input sets.

    Replay can restore a marker before its payment. The marker then already
    says who entered that month, so leave it as it is.
    """
    if marker is None or input_period.unit != MONTH:
        return []
    return [
        month
        for month in input_period.get_subperiods(MONTH)
        if get_stored_input(marker, month, branch_name) is None
        or get_stored_input(holder, month, branch_name) is not None
    ]


def install_part_d_lis_payment_allocation_tracking():
    # Situation builders and direct simulation writes share these holder methods.
    set_input = Holder.set_input
    if getattr(set_input, "_tracks_part_d_lis_payment_allocation", False):
        return
    delete_arrays = Holder.delete_arrays

    @wraps(set_input)
    def set_payment_input(holder, period, array, branch_name="default"):
        simulation = holder.simulation
        marker_name = _PAYMENT_ALLOCATION_MARKERS.get(holder.variable.name)
        if (
            marker_name is None
            or holder.variable.definition_period != MONTH
            or holder.variable.is_neutralized
            or simulation is None
            or marker_name not in simulation.tax_benefit_system.variables
        ):
            return set_input(holder, period, array, branch_name)

        input_period = _input_period(period)
        if input_period.unit == YEAR:
            # Core preserves months that already have a supplied value on this branch.
            unallocated_months = [
                month
                for month in input_period.get_subperiods(MONTH)
                if get_stored_input(holder, month, branch_name) is None
            ]
            result = set_input(holder, input_period, array, branch_name)
            date_marker = _date_marker(holder)
            for month in unallocated_months:
                payment = get_stored_input(holder, month, branch_name)
                if payment is not None:
                    if date_marker is not None:
                        nobody = date_marker.default_array()
                        set_input(date_marker, month, nobody, branch_name)
                    allocated = payment > 0
                    if allocated.any():
                        marker = holder.population.get_holder(marker_name)
                        set_input(marker, month, allocated, branch_name)
            return result

        marker = holder.population._holders.get(marker_name)
        replaces_allocated_payment = _replaces_allocated_payment(
            holder, marker, input_period, branch_name
        )
        date_marker = _date_marker(holder)
        months = _months_to_record(holder, date_marker, input_period, branch_name)
        result = set_input(holder, input_period, array, branch_name)
        for month in months:
            payment = get_stored_input(holder, month, branch_name)
            if payment is not None:
                set_input(date_marker, month, payment > 0, branch_name)
        # An explicit monthly replacement establishes its date even when its amount
        # is unchanged.
        if replaces_allocated_payment:
            set_input(marker, input_period, marker.default_array(), branch_name)
        return result

    @wraps(delete_arrays)
    def delete_payment_input(holder, period=None, branch_name="default"):
        result = delete_arrays(holder, period, branch_name)
        for markers in (_PAYMENT_ALLOCATION_MARKERS, _PAYMENT_DATE_MARKERS):
            marker = holder.population._holders.get(markers.get(holder.variable.name))
            if marker is not None:
                delete_arrays(marker, period, branch_name)
        return result

    set_payment_input._tracks_part_d_lis_payment_allocation = True
    Holder.set_input = set_payment_input
    Holder.delete_arrays = delete_payment_input
