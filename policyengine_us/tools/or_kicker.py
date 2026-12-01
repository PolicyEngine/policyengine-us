from collections import defaultdict

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import YEAR, period as as_period
from policyengine_core.simulations.helpers import transform_to_strict_syntax

from policyengine_us.tools.general import has_input_for_period


OR_TAX_BEFORE_CREDITS = "or_income_tax_before_credits"
REPORTED_OR_TAX_BEFORE_CREDITS = "or_reported_income_tax_before_credits"


def _annual_period(key):
    try:
        period = as_period(key)
    except (ValueError, TypeError):
        return None
    if period.unit == YEAR and period.size == 1:
        return period


def _complete_tax_units(situation, tax_units):
    # Core assigns a singleton to each unlisted person. Declare those units
    # before it sizes input arrays, so their slots start at the missing value.
    people = situation.get("people")
    if not isinstance(people, dict):
        return
    unassigned = set(map(str, people))
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict):
            return
        members = transform_to_strict_syntax(tax_unit.get("members", []))
        if not isinstance(members, list) or any(
            not isinstance(member, str) for member in members
        ):
            return
        for member in members:
            unassigned.discard(member)

    unit_ids = set(map(str, tax_units))
    for person in unassigned:
        unit_id = person
        while unit_id in unit_ids:
            unit_id += "_tax_unit"
        tax_units[unit_id] = {"members": [person]}
        unit_ids.add(unit_id)


def move_sparse_oregon_tax_inputs(situation, default_period):
    """Keep the supplied entries of a sparse annual Oregon tax input."""
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict):
        return

    tax_axes = [
        axis
        for group in situation.get("axes") or ()
        for axis in group
        if axis.get("name") == OR_TAX_BEFORE_CREDITS
    ]
    if not tax_axes and not any(
        isinstance(tax_unit, dict) and OR_TAX_BEFORE_CREDITS in tax_unit
        for tax_unit in tax_units.values()
    ):
        return
    _complete_tax_units(situation, tax_units)
    if len(tax_units) < 2:
        return

    axis_periods = set()
    for axis in tax_axes:
        period = _annual_period(axis.get("period", default_period))
        if period is not None:
            axis["name"] = REPORTED_OR_TAX_BEFORE_CREDITS
            axis["period"] = str(period)
            axis_periods.add(period)

    reports_by_period = defaultdict(list)
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict) or OR_TAX_BEFORE_CREDITS not in tax_unit:
            continue
        reports = tax_unit[OR_TAX_BEFORE_CREDITS]
        if isinstance(reports, dict):
            reports = reports.copy()
        elif default_period is not None:
            reports = {default_period: reports}
        else:
            continue
        for key, amount in reports.items():
            period = _annual_period(key)
            if amount is not None and period is not None:
                reports_by_period[period].append((tax_unit, reports, key, amount))

    # Core fills omitted entries of ordinary tax with zero. Store only sparse
    # years separately so an explicit zero remains distinguishable for the kicker.
    for period, reports in reports_by_period.items():
        reporting_units = {id(tax_unit) for tax_unit, _, _, _ in reports}
        if len(reporting_units) == len(tax_units) and period not in axis_periods:
            continue
        for tax_unit, tax_inputs, key, amount in reports:
            tax_unit.setdefault(REPORTED_OR_TAX_BEFORE_CREDITS, {})[str(period)] = (
                amount
            )
            del tax_inputs[key]
            if tax_inputs:
                tax_unit[OR_TAX_BEFORE_CREDITS] = tax_inputs
            else:
                del tax_unit[OR_TAX_BEFORE_CREDITS]


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
