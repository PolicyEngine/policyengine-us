from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)


def entry_or_calculated(person, name, period, calculated):
    """Each child's entered value, or the calculated one without an entry.

    When one child has an entry, Core gives the others the variable's default
    and skips its formula. `calculated` returns everyone's value.
    """
    value = person(name, period)
    entered = reported(person, name, period)
    if entered.all() or not entered.any():
        return value
    stored = np.asarray(value.decode_to_str()).astype(str)
    # set_input, as on a branch, replaces everyone's values and leaves the
    # original entries as they were. If the two differ, every value is entered.
    default = person.simulation.get_holder(name).variable.default_value.name
    original = [
        default if entry is None else getattr(entry, "name", str(entry))
        for entry in entered_values(person, name, period)
    ]
    if (stored != np.array(original, dtype=str)).any():
        return value
    return np.where(entered, stored, calculated())
