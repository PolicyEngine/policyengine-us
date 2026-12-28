import numpy as np


def claim_amount(person, period, parameters, read):
    """NJDOL changes these amounts each January 1 for new claims only."""
    current = read(parameters(period).gov.states.nj.dol.unemployment_insurance)
    continuing = person("unemployment_insurance_benefit_year_start_day", period) < 0
    # The first verified schedule in wba and eligibility is for 2024.
    # Keep the existing schedule when the preceding year is unverified.
    if period.start.year <= 2024 or not np.any(continuing):
        return current
    previous = read(
        parameters(period.last_year).gov.states.nj.dol.unemployment_insurance
    )
    return np.where(continuing, previous, current)
