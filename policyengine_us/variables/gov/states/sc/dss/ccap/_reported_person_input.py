import numpy as np


def reported_person_input(person, variable, period):
    """Identify supplied values, including zeros, in a person input array."""
    simulation = person.simulation
    holder = person.get_holder(variable)
    if period not in holder.get_input_periods(simulation.branch_name):
        return np.zeros(person.count, dtype=bool)

    # Core fills omitted entries in a household array with the variable's
    # default. Use the original household to distinguish omissions from zeros.
    situation = simulation.situation_input or {}
    people = situation.get("people")
    if not people:
        return np.ones(person.count, dtype=bool)

    input_period = str(period)
    default_period = str(simulation.default_input_period)
    reported = []
    for inputs in people.values():
        value = inputs.get(variable)
        if isinstance(value, dict):
            reported.append(
                any(
                    str(key) == input_period and item is not None
                    for key, item in value.items()
                )
            )
        else:
            reported.append(default_period == input_period and value is not None)

    for group in situation.get("axes") or ():
        for axis in group:
            if (
                axis["name"] == variable
                and str(axis.get("period", default_period)) == input_period
            ):
                reported[axis.get("index", 0)] = True

    # A later whole-array input can also supply a variable absent at setup.
    if not any(reported):
        return np.ones(person.count, dtype=bool)
    return np.tile(reported, person.count // len(reported))
