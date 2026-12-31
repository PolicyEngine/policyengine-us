from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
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
    return np.where(entered, value.decode_to_str(), calculated())
