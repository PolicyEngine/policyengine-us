"""Basic amounts for the always-on ``ss_pia`` and ``ss_wep_reduction``.

The formula and the yearly increases are the household calculator's own
(``pia.compute_pia`` and ``cola.apply_colas``). This module finds each worker's
year of eligibility, cuts average earnings to the dollar, takes off the
pension reduction and groups workers who share an answer.
"""

from decimal import Decimal

import numpy as np

from .cola import apply_colas, exposed_events, read_parameter_events
from .pia import compute_pia

# The calculator's formula and increases start with workers first eligible in
# 1983. Earlier cohorts had other rounding rules, and those before 1979 had
# another formula.
FIRST_SUPPORTED_YEAR = 1983

# The projected indexes end in 2100, so the formula and the increases do too.
LAST_PROJECTED_YEAR = 2100


def counted_birth_years(person, period):
    """Birth year that sets each worker's year of turning 62.

    The law counts a birthday on January 1 in the year before (20 CFR
    404.2(c)(4)). An entered year of eligibility comes first and stands for a
    worker who turned 62 in it. Once anybody enters a birth year, the engine
    stores 0 for whoever left it blank, so the age gives theirs.
    """
    entered = person("birth_year", period)
    from_age = period.start.year - person("age", period)
    new_years_day = (person("social_security_birth_month", period) == 1) & (
        person("social_security_birth_day", period) == 1
    )
    birth_year = np.where(entered > 0, entered, from_age).astype(int) - new_years_day
    eligible = person("social_security_retirement_worker_eligibility_year", period)
    return np.where(eligible > 0, eligible - 62, birth_year)


def eligibility_years(parameters, birth_year, year):
    """Year of turning 62, for each worker (42 U.S.C. 415(a)(3)(B)).

    This is the first year in which the worker has reached the minimum
    retirement age of that same year, so a later change to the age doesn't
    move workers who are already eligible. ``parameters`` is the parameter
    tree.

    A worker who is still younger can only become eligible earlier through
    disability or death, so the year asked for stands in for that year. A
    pre-1983 cohort shares the first bucket for grouping only. ss_pia
    handles unsupported cohorts separately before computing increases.
    """
    birth_year = np.asarray(birth_year)
    minimum_age = parameters.gov.ssa.social_security.minimum_retirement_age
    result = np.full(birth_year.shape, year, dtype=int)
    for candidate in range(year, FIRST_SUPPORTED_YEAR - 1, -1):
        reached = np.floor(birth_year + minimum_age(f"{candidate}-01-01"))
        result = np.where(reached <= candidate, candidate, result)
    return result


def whole_dollar_aime(aime):
    """Cut AIME to the dollar (42 U.S.C. 415(e)(2))."""
    return np.floor(np.maximum(aime, 0)).astype(float)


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
    workers = np.column_stack((aime, np.round(reduction.astype(float), 3)))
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
