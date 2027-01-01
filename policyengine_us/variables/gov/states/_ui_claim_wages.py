"""The base-period wages of an unemployment claim that runs past January 1."""

import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def claim_wages(person):
    """Return a reader of a claim's wage inputs that takes the same arguments as person.

    A claim rests on the wages of its base period, which ended before its benefit year
    began. So they don't change while it runs. A claim that began last year has a
    negative start day. If a wage input has no entry for the new year, the model grows
    last year's amount with incomes, as a new claim would need. For the old claim, this
    reads last year's amount as it was.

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
        began_last_year = (
            person("unemployment_insurance_benefit_year_start_day", period) < 0
        )
        variable = simulation.tax_benefit_system.get_variable(name)
        if (
            not np.any(began_last_year)
            or has_input_for_period(simulation, name, period)
            # A reform can work the wages out. Then nothing grew them.
            or variable.get_formula(period) is not None
        ):
            return wages
        return np.where(began_last_year, person(name, period.last_year), wages)

    return read
