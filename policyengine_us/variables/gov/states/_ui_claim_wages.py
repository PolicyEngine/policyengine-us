"""The base-period wages of an unemployment claim that runs past January 1."""

import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def claim_wages(person):
    """Return a reader of a claim's wage inputs that takes the same arguments as person.

    A claim rests on the wages of its base period, which ended before its benefit year
    began. So they don't change while it runs. For a negative start day, read back
    to the year the claim began, at most two years, stopping at any entry or reform
    formula. A 53-week claim can cross January 1 twice.

    Use it only for wages of the base period, not for earnings in the weeks claimed.

    A recalculation with other start days (with_start_days) brings its own reader,
    because the claim rests on the same wages whatever start day is tried.
    """
    reader = getattr(person, "claim_wages", None)
    if reader is not None:
        return reader

    def read(name, period):
        wages = person(name, period)
        simulation = getattr(person, "simulation", None)
        if simulation is None or period.start.year <= FIRST_MODELED_YEAR:
            return wages
        start = person("unemployment_insurance_benefit_year_start_day", period)
        continuing = start < 0
        variable = simulation.tax_benefit_system.get_variable(name)
        if (
            not np.any(continuing)
            or has_input_for_period(simulation, name, period)
            # A reform can work the wages out. Then nothing grew them.
            or variable.get_formula(period) is not None
        ):
            return wages
        previous = period.last_year
        prior_wages = person(name, previous)
        began_earlier = start < -previous.days
        if (
            previous.start.year > FIRST_MODELED_YEAR
            and np.any(began_earlier)
            and not has_input_for_period(simulation, name, previous)
            and variable.get_formula(previous) is None
        ):
            prior_wages = np.where(
                began_earlier, person(name, previous.last_year), prior_wages
            )
        return np.where(continuing, prior_wages, wages)

    return read
