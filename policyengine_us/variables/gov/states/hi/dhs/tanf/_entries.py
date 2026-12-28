from policyengine_us.model_api import np


def has_entry(person, name, period):
    """Identify individual inputs before Core fills omitted rows with zero."""
    simulation = person.simulation
    inputs = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    if period not in inputs and period.this_year not in inputs:
        return person.filled_array(False)

    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    dates = (str(period), str(period.this_year))
    entries = []
    for row in situation.get("people", {}).values():
        value = row.get(name)
        if isinstance(value, dict):
            entered = any(
                str(key) in dates and item is not None for key, item in value.items()
            )
        else:
            entered = value is not None
        entries.append(entered)

    # Direct array inputs have no matching individual entries.
    if not any(entries) or person.count % len(entries):
        return person.filled_array(True)
    # Axes repeat the original people in order.
    return np.tile(entries, person.count // len(entries))
