import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def claim_amount(person, period, parameters, read):
    """NJDOL changes these amounts each January 1 for new claims only."""
    current = read(parameters(period).gov.states.nj.dol.unemployment_insurance)
    continuing = person("unemployment_insurance_benefit_year_start_day", period) < 0
    # The first modeled year has no verified schedule for the year before.
    if period.start.year <= FIRST_MODELED_YEAR or not np.any(continuing):
        return current
    previous = read(
        parameters(period.last_year).gov.states.nj.dol.unemployment_insurance
    )
    return np.where(continuing, previous, current)
