"""Earnings tests change for new claims each January 1. The weekly maximum
follows the year of the benefit determination under N.J.S.A. 43:21-3(c)(3).
"""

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


def weekly_maximum(person, period, parameters):
    """Use the determination year when it falls within the claim's two years."""
    year = period.start.year
    entered = person("nj_ui_determination_year", period)
    continuing = person("unemployment_insurance_benefit_year_start_day", period) < 0
    # For a continuation, default to the prior year except in 2015, when
    # the first modeled schedule applies unless 2014 is explicitly entered.
    previous = continuing & (
        (entered == year - 1) if year == FIRST_MODELED_YEAR else (entered != year)
    )
    following = ~continuing & (entered == year + 1)
    maximum = parameters(period).gov.states.nj.dol.unemployment_insurance.wba.max_amount
    if np.any(previous):
        prior = parameters(period.last_year).gov.states.nj.dol.unemployment_insurance
        maximum = np.where(previous, prior.wba.max_amount, maximum)
    if np.any(following):
        future = parameters(period.offset(1)).gov.states.nj.dol.unemployment_insurance
        maximum = np.where(following, future.wba.max_amount, maximum)
    return maximum
