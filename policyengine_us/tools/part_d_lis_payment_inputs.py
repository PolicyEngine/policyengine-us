"""Retain SSI and MSP payment dates for Extra Help carryover."""

from contextvars import ContextVar
from functools import wraps
from numbers import Real

import numpy as np
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.holders import Holder
from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import DAY, MONTH, YEAR, period as to_period
from policyengine_core.simulations import Simulation
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.tools import eval_expression


_PAYMENT_ALLOCATION_MARKERS = {
    "ssi": "ssi_payment_was_allocated",
}
# What each person entered, apart from the amounts Core stores for them.
_DATED = "msp_dated_payment"
_UNDATED = "msp_undated_payment"
# Marks a month that a person's own entries leave with $0. A plain zero can
# also be a blank.
_SETTLED_AT_ZERO = -1
# The rule for July through December changed on June 7, 2010 (75 FR 19825). A run
# of months from an earlier year still confirms only the year.
_FIRST_YEAR_RUNS_NAME_MONTHS = 2010
# While stored inputs are loaded: the records among them, which stand as saved.
_LOADED_RECORDS = ContextVar("loaded_msp_records", default=None)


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
    if (
        period.unit not in (DAY, MONTH, YEAR)
        or period.size < 1
        or period.start.day != 1
    ):
        return None
    start, stop = period.start, period.stop
    if period.unit == DAY and period.size > 1 and stop.offset(1, DAY).day != 1:
        return None
    count = 12 * (stop.year - start.year) + stop.month - start.month + 1
    first = start.period(MONTH)
    return [first.offset(i) for i in range(count)]


def _amount(value):
    """Read an amount as Core does, or return None if it isn't a number."""
    if isinstance(value, str):
        try:
            value = np.asarray(eval_expression(value)).item()
        except Exception:
            return None  # Core reports what is wrong.
    if isinstance(value, bool) or not isinstance(value, Real) or value != value:
        return None
    return value


def _msp_entries_by_month(entries):
    """Rewrite one person's msp entries in days as the months they cover.

    Months the person also entered by themselves, or in a shorter run of days,
    keep their amounts. The others share what is left.
    """
    try:
        by_period = {to_period(key): value for key, value in entries.items()}
        in_days = sorted(
            (period for period in by_period if period.unit == DAY),
            key=lambda period: (period.size, period.start),
        )
    except (AttributeError, ValueError):
        return entries  # Core reports what is wrong.
    if not in_days:
        return entries

    written = {str(period): value for period, value in by_period.items()}
    typed = set(written)
    for period in in_days:
        months = _entry_months(period)
        amount = _amount(by_period[period])
        if months is None or amount is None:
            continue
        if len(months) >= 12:
            # A yearly total. Core has no other name for, say, 18 months.
            year = str(months[0].start.period(YEAR, len(months) // 12))
            if len(months) % 12 == 0 and written.get(year, amount) == amount:
                del written[str(period)]
                written[year] = amount
            continue
        names = [str(month) for month in months]
        known = {name: _amount(written[name]) for name in names if name in written}
        if None in known.values():
            continue
        left = amount - sum(known.values())
        if len(known) == len(names) and not typed.issuperset(known):
            if round(left, 2) != 0:
                return entries  # Core compares entries that disagree.
        del written[str(period)]
        if known:
            left = max(left, 0)
        for name in names:
            if name not in known:
                written[name] = left / (len(names) - len(known))
    return written


def name_msp_months(situation):
    """Rewrite everyone's msp entries in days as the months they cover.

    Core before 3.49.44 stores entries period by period, with a zero for
    everyone who didn't make that entry. One person's "2025-07" then erases
    another's "2025-07-01", unless both are written the same way.
    """
    people = situation.get("people") if isinstance(situation, dict) else None
    # An axis finds the entry it varies by the period as written.
    if not isinstance(people, dict) or "'msp'" in str(situation.get("axes")):
        return situation
    renamed = {
        name: {**inputs, "msp": _msp_entries_by_month(inputs["msp"])}
        for name, inputs in people.items()
        if isinstance(inputs, dict) and isinstance(inputs.get("msp"), dict)
    }
    return {**situation, "people": {**people, **renamed}} if renamed else situation


def _record_key(record, month, branch_name):
    return record, str(month), branch_name


def _keeps_loaded_records(load):
    """Let saved records stand while a function loads stored inputs.

    A sample is rebuilt from the months Core stored and from these records, in
    any order. A stored month alone would read as an entry for that month.
    """

    @wraps(load)
    def load_inputs(*args, **kwargs):
        token = _LOADED_RECORDS.set(set())
        try:
            return load(*args, **kwargs)
        finally:
            _LOADED_RECORDS.reset(token)

    return load_inputs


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
    if isinstance(array, str):
        array = eval_expression(array)

    dated = holder.population.get_holder(_DATED)
    undated = holder.population.get_holder(_UNDATED)

    def recorded(record, month):
        amount = get_stored_input(record, month, branch_name)
        return record.default_array() if amount is None else amount

    # As in Core, a month replaces what was there, and so does a run of months
    # entered again. Any other entry adds what the known months leave over.
    replaces = len(months) == 1 or (
        period.unit == MONTH
        and get_stored_input(holder, period, branch_name) is not None
    )
    result = set_input(holder, period, array, branch_name)

    # Core has checked the entry, so read it as Core does.
    entry = holder._to_array(array, divide=True)
    names_months = len(months) == 1 or (
        len(months) < 12 and period.start.year >= _FIRST_YEAR_RUNS_NAME_MONTHS
    )
    if replaces:
        known = {month: (0, recorded(undated, month)) for month in months}
    else:
        known = {
            month: (recorded(dated, month), recorded(undated, month))
            for month in months
        }
    # What each month already holds of this total, and whether it is still open.
    counted = [
        (
            np.maximum(with_date, 0)
            + (0 if names_months else np.maximum(without_date, 0))
        )
        for with_date, without_date in known.values()
    ]
    is_open = [
        (with_date == 0) & (names_months | (without_date == 0))
        for with_date, without_date in known.values()
    ]
    # Amounts are stored in single precision, so round what the known months leave
    # to the cent. An entry of its own can be one month's share of a longer one,
    # less than a cent, so keep that to a hundredth of a cent.
    held = sum(counted)
    left = np.where(held > 0, np.round(entry - held, 2), np.round(entry, 4))
    left = np.maximum(left, 0)
    share = np.where(
        left > 0,
        left / np.maximum(sum(np.asarray(month, int) for month in is_open), 1),
        np.where(entry > 0, _SETTLED_AT_ZERO, 0),
    )
    # A zero beside somebody's amount can be a blank, so it leaves a yearly
    # total alone. A month set to zero for everyone clears it.
    clears = (entry > 0) | (replaces and not entry.any())
    loaded = _LOADED_RECORDS.get() or ()
    for (month, (with_date, without_date)), opens in zip(known.items(), is_open):
        if names_months:
            with_date = np.where(opens, share, with_date)
            without_date = np.where(clears, 0, without_date)
        else:
            without_date = np.where(opens, share, without_date)
        for record, amount in ((dated, with_date), (undated, without_date)):
            if _record_key(record, month, branch_name) in loaded:
                continue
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
        loaded = _LOADED_RECORDS.get()
        if loaded is not None and holder.variable.name in (_DATED, _UNDATED):
            loaded.add(_record_key(holder, to_period(period), branch_name))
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
    Simulation.build_from_dataset = _keeps_loaded_records(Simulation.build_from_dataset)
    SimulationBuilder.build_from_variables = _keeps_loaded_records(
        SimulationBuilder.build_from_variables
    )
