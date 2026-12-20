from collections import defaultdict

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import DAY, MONTH, YEAR, period as as_period
from policyengine_core.simulations.helpers import transform_to_strict_syntax

from policyengine_us.tools.general import has_input_for_period


OR_TAX_BEFORE_CREDITS = "or_income_tax_before_credits"
REPORTED_OR_TAX_BEFORE_CREDITS = "or_reported_income_tax_before_credits"
OR_PRIOR_YEAR_TAX = "or_tax_before_credits_in_prior_year"
REPORTED_OR_PRIOR_YEAR_TAX = "or_reported_tax_before_credits_in_prior_year"
OR_REPORTED_INPUT_COMPANIONS = {
    OR_TAX_BEFORE_CREDITS: REPORTED_OR_TAX_BEFORE_CREDITS,
    OR_PRIOR_YEAR_TAX: REPORTED_OR_PRIOR_YEAR_TAX,
}


def annual_oregon_kicker_period(key):
    """Calendar year a Core YEAR-variable period selector stores into, or None."""
    if isinstance(key, bool):
        return None
    try:
        period = as_period(key)
    except (ValueError, TypeError):
        return None
    if period.start.day != 1 or period.start.month != 1:
        return None
    if period.unit == YEAR and period.size == 1:
        return period
    if period.unit == MONTH and 1 <= period.size <= 12:
        return period.this_year
    if period.unit == DAY and period.stop.year == period.start.year:
        return period.this_year
    return None


_annual_period = annual_oregon_kicker_period


def _complete_tax_units(situation, tax_units):
    # Match Core's SimulationBuilder.place_people_in_no_group: if the only
    # declared tax unit lists nobody, Core assigns everyone to it; otherwise
    # each unlisted person gets a singleton in declared person order.
    people = situation.get("people")
    if not isinstance(people, dict):
        return
    people_ids = list(map(str, people))
    assigned = set()
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict):
            return
        members = transform_to_strict_syntax(tax_unit.get("members", []))
        if not isinstance(members, list) or any(
            not isinstance(member, str) for member in members
        ):
            return
        assigned.update(members)

    unassigned = [person for person in people_ids if person not in assigned]
    if len(tax_units) == 1 and len(unassigned) == len(people_ids):
        return

    unit_ids = set(map(str, tax_units))
    for person in unassigned:
        unit_id = person
        while unit_id in unit_ids:
            unit_id = f"{unit_id}_"
        tax_units[unit_id] = {"members": [person]}
        unit_ids.add(unit_id)


def _move_sparse_variable(
    situation, tax_units, default_period, public_var, reported_var
):
    tax_axes = [
        axis
        for group in situation.get("axes") or ()
        for axis in group
        if axis.get("name") == public_var
    ]
    if not tax_axes and not any(
        isinstance(tax_unit, dict) and public_var in tax_unit
        for tax_unit in tax_units.values()
    ):
        return

    axis_periods = set()
    for axis in tax_axes:
        raw_period = axis.get("period")
        period = _annual_period(default_period if raw_period is None else raw_period)
        if period is not None:
            axis["name"] = reported_var
            axis["period"] = str(period)
            axis_periods.add(period)

    reports_by_period = defaultdict(list)
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict) or public_var not in tax_unit:
            continue
        reports = tax_unit[public_var]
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

    # Core fills omitted entries with zero. Store sparse years separately so an
    # explicit zero remains distinguishable from an omitted tax unit.
    for period, reports in reports_by_period.items():
        reporting_units = {id(tax_unit) for tax_unit, _, _, _ in reports}
        if len(reporting_units) == len(tax_units) and period not in axis_periods:
            continue
        for tax_unit, tax_inputs, key, amount in reports:
            tax_unit.setdefault(reported_var, {})[str(period)] = amount
            del tax_inputs[key]
            if tax_inputs:
                tax_unit[public_var] = tax_inputs
            else:
                del tax_unit[public_var]


def move_sparse_oregon_tax_inputs(situation, default_period):
    """Keep the supplied entries of sparse annual Oregon kicker tax inputs."""
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict):
        return

    public_vars = set(OR_REPORTED_INPUT_COMPANIONS)
    has_axis = any(
        axis.get("name") in public_vars
        for group in situation.get("axes") or ()
        for axis in group
    )
    has_unit_input = any(
        isinstance(tax_unit, dict) and any(v in tax_unit for v in public_vars)
        for tax_unit in tax_units.values()
    )
    if not has_axis and not has_unit_input:
        return
    _complete_tax_units(situation, tax_units)
    if len(tax_units) < 2:
        return

    for public_var, reported_var in OR_REPORTED_INPUT_COMPANIONS.items():
        _move_sparse_variable(
            situation, tax_units, default_period, public_var, reported_var
        )


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
