from types import SimpleNamespace

import numpy as np


def claim_amount(person, period, parameters, read):
    """NJDOL changes these amounts each January 1 for new claims only."""
    schedule = parameters(period).gov.states.nj.dol.unemployment_insurance
    current = read(schedule)
    continuing = person("unemployment_insurance_benefit_year_start_day", period) < 0
    if period.start.year <= 2014 or not np.any(continuing):
        return current
    previous = parameters(period.last_year).gov.states.nj.dol.unemployment_insurance
    if period.start.year == 2015:
        # Only the weekly maximum is documented for 2014. Keep the 2015
        # earnings tests for continuations instead of the undated defaults.
        previous = SimpleNamespace(wba=previous.wba, eligibility=schedule.eligibility)
    return np.where(continuing, read(previous), current)
