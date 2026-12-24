"""Retain SSI and MSP payment dates for Extra Help carryover."""

from functools import wraps

import numpy as np
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.holders import Holder
from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import DAY, MONTH, YEAR, period as to_period


_PAYMENT_ALLOCATION_MARKERS = {
    "ssi": "ssi_payment_was_allocated",
}
# What each person entered, apart from the amounts Core stores for them.
_DATED = "msp_dated_payment"
_UNDATED = "msp_undated_payment"


def payment_allocation(person, month, payment_name):
    """Read the annual-allocation marker from the payment's branch."""
    simulation = person.simulation
    marker_name = _PAYMENT_ALLOCATION_MARKERS[payment_name]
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


def msp_payment_entered(person, month, *, dated):
    """Read who entered an msp payment that covers this month.

    A dated payment names the month. An undated one is a yearly total.
    """
    simulation = person.simulation
    record = simulation.get_holder(_DATED if dated else _UNDATED)
    # Track this read even when nothing is recorded, as payment_allocation does.
    record._record_store(month, next_sequence_number())
    branch = record._branch_storing(month, simulation.branch_name)
    abolished = simulation.tax_benefit_system.parameters(month).gov.abolitions["msp"]
    if (
        branch is None
        or abolished
        or simulation.get_holder("msp").variable.is_neutralized
    ):
        return person.filled_array(False)
    amount = get_stored_input(record, month, branch)
    return person.filled_array(False) if amount is None else amount > 0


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


def _entry_months(period):
    """List the months an entry names, or None if it isn't made of whole months.

    Core reads the first day of a month as that month.
    """
    if period.unit not in (DAY, MONTH, YEAR) or period.start.day != 1:
        return None
    start, stop = period.start, period.stop
    if period.unit == DAY and period.size > 1 and stop.offset(1, DAY).day != 1:
        return None
    count = 12 * (stop.year - start.year) + stop.month - start.month + 1
    first = start.period(MONTH)
    return [first.offset(i) for i in range(count)]


def name_msp_months(situation):
    """Rewrite each person's msp entries in days as the months or years they cover.

    Core before 3.49.44 stores entries period by period, with a zero for
    everyone who didn't make that entry. One person's "2025-07" then erases
    another's "2025-07-01", unless both are written the same way.
    """
    people = situation.get("people") if isinstance(situation, dict) else None
    if not isinstance(people, dict):
        return situation
    renamed = {}
    for name, inputs in people.items():
        entries = inputs.get("msp") if isinstance(inputs, dict) else None
        if not isinstance(entries, dict):
            continue
        try:
            periods = {key: to_period(key) for key in entries}
        except ValueError:
            continue  # Core reports what is wrong.
        written = {str(period) for period in periods.values()}
        by_month = {}
        for key, amount in entries.items():
            months = _entry_months(periods[key]) if periods[key].unit == DAY else None
            if months is not None and len(months) % 12 == 0:
                months = [months[0].start.period(YEAR, len(months) // 12)]
            if (
                months is None
                or isinstance(amount, bool)
                or not isinstance(amount, (int, float))
                or not written.isdisjoint(map(str, months))
            ):
                by_month[key] = amount
                continue
            written.update(map(str, months))
            by_month |= {str(month): amount / len(months) for month in months}
        renamed[name] = {**inputs, "msp": by_month}
    return {**situation, "people": {**people, **renamed}} if renamed else situation


def _set_msp_input(set_input, holder, period, array, branch_name):
    """Store an msp entry, and record for whom and for which months it was made.

    Core keeps one amount per person and month. From it alone nobody can tell
    an entry from a share of a yearly total or, beside another household, from
    a copy of an earlier month. A run of months isn't split at all.
    """
    months = _entry_months(period)
    if months is None:
        # Core refuses the period or stores nothing a month can use.
        return set_input(holder, period, array, branch_name)
    if len(months) == 1:
        period = months[0]

    dated = holder.population.get_holder(_DATED)
    undated = holder.population.get_holder(_UNDATED)

    def recorded(record, month):
        amount = get_stored_input(record, month, branch_name)
        return record.default_array() if amount is None else amount

    # A sample is rebuilt from the months Core stored and from these records,
    # in either order. A record without its payment is one just restored.
    restored = (
        len(months) == 1
        and get_stored_input(dated, period, branch_name) is not None
        and not any(
            stored.contains(period) for stored in holder.get_input_periods(branch_name)
        )
    )
    # As in Core, a month replaces what was there, and so does a run of months
    # entered again. Any other entry adds what the known months leave over.
    replaces = len(months) == 1 or (
        period.unit == MONTH
        and get_stored_input(holder, period, branch_name) is not None
    )
    result = set_input(holder, period, array, branch_name)
    if restored:
        return result

    # Core has checked the entry, so read it as Core does.
    entry = holder._to_array(array, divide=True)
    names_months = len(months) < 12
    if replaces:
        known = {month: (0, 0) for month in months}
    else:
        known = {
            month: (recorded(dated, month), recorded(undated, month))
            for month in months
        }
    total = sum(
        with_date + (0 if names_months else without_date)
        for with_date, without_date in known.values()
    )
    # Amounts are stored in single precision, so round to the cent.
    share = np.maximum(np.round(entry - total, 2), 0) / len(months)
    for month, (with_date, without_date) in known.items():
        if names_months:
            with_date = with_date + share
            without_date = np.where(entry > 0, 0, without_date)
        else:
            without_date = without_date + share
        for record, amount in ((dated, with_date), (undated, without_date)):
            amount = np.broadcast_to(amount, entry.shape)
            set_input(record, month, amount, branch_name)
    return result


def install_part_d_lis_payment_allocation_tracking():
    # Situation builders and direct simulation writes share these holder methods.
    set_input = Holder.set_input
    if getattr(set_input, "_tracks_part_d_lis_payment_allocation", False):
        return
    delete_arrays = Holder.delete_arrays

    @wraps(set_input)
    def set_payment_input(holder, period, array, branch_name="default"):
        simulation = holder.simulation
        if (
            holder.variable.name == "msp"
            and holder.variable.definition_period == MONTH
            and not holder.variable.is_neutralized
            and simulation is not None
            and _DATED in simulation.tax_benefit_system.variables
        ):
            return _set_msp_input(
                set_input, holder, to_period(period), array, branch_name
            )
        marker_name = _PAYMENT_ALLOCATION_MARKERS.get(holder.variable.name)
        if (
            marker_name is None
            or holder.variable.definition_period != MONTH
            or holder.variable.is_neutralized
            or simulation is None
            or marker_name not in simulation.tax_benefit_system.variables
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
                        marker = holder.population.get_holder(marker_name)
                        set_input(marker, month, allocated, branch_name)
            return result

        marker = holder.population._holders.get(marker_name)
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
    def delete_payment_input(holder, period=None, branch_name="default"):
        result = delete_arrays(holder, period, branch_name)
        name = holder.variable.name
        records = (
            (_DATED, _UNDATED)
            if name == "msp"
            else (_PAYMENT_ALLOCATION_MARKERS.get(name),)
        )
        for record_name in records:
            record = holder.population._holders.get(record_name)
            if record is not None:
                delete_arrays(record, period, branch_name)
        return result

    set_payment_input._tracks_part_d_lis_payment_allocation = True
    Holder.set_input = set_payment_input
    Holder.delete_arrays = delete_payment_input
