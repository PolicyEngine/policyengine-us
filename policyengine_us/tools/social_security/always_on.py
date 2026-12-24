"""Basic amounts for the always-on ``ss_pia`` and ``ss_wep_reduction``.

The formula and the yearly increases are the household calculator's own
(``pia.compute_pia`` and ``cola.apply_colas``). This module only finds each
worker's year of eligibility and groups workers who share an answer.
"""

from decimal import Decimal

import numpy as np

from .cola import apply_colas, exposed_events, read_parameter_events
from .pia import compute_pia

# The calculator's formula and increases start with workers first eligible in
# 1983. Earlier cohorts had other rounding rules, and those before 1979 had
# another formula.
FIRST_SUPPORTED_YEAR = 1983


def eligibility_years(birth_year, year, minimum_age):
    """Year of turning 62, for each worker (42 U.S.C. 415(a)(3)(B)).

    A worker who is still younger can only become eligible earlier through
    disability or death, so the year asked for stands in for that year. A
    worker who turned 62 before 1983 is treated as one who did so in 1983.
    """
    reaches_minimum_age = np.floor(np.asarray(birth_year) + minimum_age)
    return np.clip(reaches_minimum_age, FIRST_SUPPORTED_YEAR, year).astype(int)


def whole_dollar_aime(aime):
    """Cut AIME to the dollar (42 U.S.C. 415(b)(1)).

    Rounding to the cent first keeps single-precision noise from taking a
    dollar off an amount that is already whole.
    """
    return np.floor(np.round(np.maximum(np.asarray(aime, dtype=float), 0), 2))


def cohort_formula(parameters, eligibility_year):
    """Bend points and factors of one eligibility year.

    ``parameters`` is the parameter tree, not a snapshot: only this one scale
    is read at the earlier date.
    """
    scale = parameters.gov.ssa.social_security.pia.formula_factors(
        f"{eligibility_year}-01-01"
    )
    return tuple(scale.thresholds[1:3]), tuple(scale.rates)


def basic_amounts(parameters, aime, reduction, eligibility_year, year):
    """Monthly PIA paid in ``year``: the first PIA, then every increase since.

    ``reduction`` comes off the first PIA, before any increase, as 42 U.S.C.
    415(a)(7)(B)(i) says for the Windfall Elimination Provision.
    """
    result = np.zeros(len(aime))
    last_check = f"{year}-12"
    # Rounding clears single-precision noise from the stored reduction.
    workers = np.column_stack((aime, np.round(reduction, 3)))
    for cohort in np.unique(eligibility_year):
        cohort = int(cohort)
        bend_points, factors = cohort_formula(parameters, cohort)
        events = ()
        if cohort < year:
            events = exposed_events(
                cohort, last_check, read_parameter_events(parameters, year)
            )
        in_cohort = eligibility_year == cohort
        unique, position = np.unique(workers[in_cohort], axis=0, return_inverse=True)
        amounts = []
        for worker_aime, worker_reduction in unique.tolist():
            first = compute_pia(
                worker_aime,
                cohort,
                bend_points=bend_points,
                factors=factors,
                round_result=False,
            )
            first = max(first - Decimal(str(worker_reduction)), 0)
            amounts.append(float(apply_colas(first, cohort, last_check, events)))
        result[in_cohort] = np.array(amounts)[position.reshape(-1)]
    return result
