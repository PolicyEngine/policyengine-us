from collections import defaultdict

from policyengine_core import periods
from policyengine_core.simulations.helpers import transform_to_strict_syntax


def preserve_partial_filer_identification(situation, default_period, variable):
    """Keep omitted filer identification distinct from an explicit false."""
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict) or any(
        not isinstance(unit, dict) for unit in tax_units.values()
    ):
        return

    supplied = defaultdict(dict)
    try:
        for unit_id, unit in tax_units.items():
            values = unit.get(variable.name)
            if values is None:
                continue
            if not isinstance(values, dict):
                values = {default_period: values}
            for period, value in values.items():
                year = str(periods.period(period))
                if value is not None:
                    supplied[year][unit_id] = int(variable.check_set_value(value))
    except (TypeError, ValueError):
        # Leave invalid input to Core's usual validation.
        return
    if not supplied:
        return

    # Core creates singleton tax units for any people left unassigned.
    people = situation.get("people")
    if not isinstance(people, dict):
        return
    unassigned = {str(person_id) for person_id in people}
    for unit in tax_units.values():
        members = transform_to_strict_syntax(unit.get("members", []))
        if not isinstance(members, list) or any(
            not isinstance(member, str) for member in members
        ):
            return
        unassigned.difference_update(members)
    if unassigned.intersection(map(str, tax_units)):
        return

    # A grid over the aggregate Boolean uses Core's regular axis inputs.
    axes = situation.get("axes") or []
    if any(axis.get("name") == variable.name for group in axes for axis in group):
        return

    unit_count = len(tax_units) + len(unassigned)
    partial_periods = {
        period for period, inputs in supplied.items() if len(inputs) < unit_count
    }
    if not partial_periods:
        return

    # Give Core the full population before it allocates an input array.
    for person_id in unassigned:
        tax_units[person_id] = {"members": [person_id]}

    for unit_id, unit in tax_units.items():
        partial = {
            period: supplied[period][unit_id]
            for period in supplied
            if period in partial_periods and unit_id in supplied[period]
        }
        if partial:
            unit["filer_eitc_identification_override"] = partial
            complete = {
                period: inputs[unit_id]
                for period, inputs in supplied.items()
                if period not in partial_periods and unit_id in inputs
            }
            if complete:
                unit[variable.name] = complete
            else:
                del unit[variable.name]
