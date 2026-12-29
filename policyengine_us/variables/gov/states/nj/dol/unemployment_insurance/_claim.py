"""The weekly maximum applies to claims starting January 1 or later (N.J.A.C. 12:15-1.2(a))."""

import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def claim_amount(person, period, parameters, read, *, first_year=FIRST_MODELED_YEAR):
    """NJDOL changes these amounts each January 1 for new claims only."""
    current = read(parameters(period).gov.states.nj.dol.unemployment_insurance)
    continuing = person("unemployment_insurance_benefit_year_start_day", period) < 0
    # Only the weekly maximum has a verified 2014 amount.
    if period.start.year <= first_year or not np.any(continuing):
        return current
    previous = read(
        parameters(period.last_year).gov.states.nj.dol.unemployment_insurance
    )
    return np.where(continuing, previous, current)
