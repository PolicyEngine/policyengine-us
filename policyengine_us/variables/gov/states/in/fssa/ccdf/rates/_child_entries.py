from policyengine_us.model_api import *


def entry_or_calculated(person, name, period, calculated):
    """Each child's entered value, or the calculated one without an entry.

    When one child has an entry, Core gives the others the variable's default
    and skips its formula. Only individual records distinguish that default
    from an entry of the same value. `calculated` returns everyone's value.
    """
    value = person(name, period)
    simulation = person.simulation
    if not has_input_for_period(simulation, name, period):
        return value

    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people")
    if not people or person.count % len(people):
        return value

    supplied = []
    for record in people.values():
        entry = (record or {}).get(name)
        if isinstance(entry, dict):
            year = period.start.year
            entry = entry.get(str(period), entry.get(str(year), entry.get(year)))
        supplied.append(entry is not None)
    if not any(supplied) or all(supplied):
        return value
    return np.where(
        np.tile(supplied, person.count // len(people)),
        value.decode_to_str(),
        calculated(),
    )
