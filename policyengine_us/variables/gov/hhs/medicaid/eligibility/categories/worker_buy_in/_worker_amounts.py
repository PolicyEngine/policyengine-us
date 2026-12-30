"""Monthly Medicaid Buy-In reports can be supplied for one worker at a time."""

import numpy as np


def worker_value(person, period, parameters, name):
    """Recompute missing rows when another worker supplies a monthly value."""
    reported = person(name, period)
    entered = person(f"{name}_entered", period)
    if not entered.any() or entered.all():
        return reported
    variable = person.simulation.tax_benefit_system.get_variable(name)
    formula = variable.get_formula(period)
    if formula is None:
        return reported
    return np.where(entered, reported, formula(person, period, parameters))
