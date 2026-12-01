import numpy as np

from policyengine_us.model_api import add, has_input_for_period


def rounded_income(person, period, total, sources):
    if has_input_for_period(person.simulation, total, period):
        return np.floor(person(total, period))
    return sum(np.floor(add(person, period, [source])) for source in sources)
