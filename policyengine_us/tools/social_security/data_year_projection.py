"""Project reported retirement benefits from their data year by statute.

Stage 1 of rule-based Social Security projection, switched on by
``gov.simulation.project_reported_social_security_retirement``. A reported
annual retirement benefit in the data year d becomes an eligibility-cohort
primary insurance amount (PIA) equivalent, and that amount then follows the
benefit formula, cost-of-living adjustments (COLAs) and claiming factors in
the scoring year t, instead of CBO outlays per capita:

    PIA_d  = b_d / (12 * f_d * C(E_d, d))
    AIME_d = the unreformed PIA formula inverted at E_d's bend points
    AIME_t = AIME_d * NAWI(E_t - 2) / NAWI(E_d - 2)
    b_t    = 12 * PIA(AIME_t; E_t, t) * C(E_t, t) * f_t

E = year - age + 62 is the year the record reaches 62, read separately in d
and in t. C(E, y) multiplies the COLAs effective each December from E through
y - 1, the COLAs in a year-y payment (42 USC 415(i)). f is the claiming factor
(42 USC 402(q), 402(w)). Bend points and average indexed monthly earnings
(AIME) both index to the national average wage index NAWI(E - 2)
(42 USC 415(a)(1)(B), 415(b)(3)), so the PIA formula is homogeneous of degree
one in them, up to the rounding of published bend points. A record whose age
stays fixed between d and t therefore keeps its place in a later cohort's
wage-indexed distribution. A record that ages keeps its cohort and gets COLAs.

Under current law b_t equals b_d when t equals d. Reforms move b_t through:

- the PIA formula path at (E_t, t), the same path the PIA-ratio lever reads;
- the full retirement age (FRA) and delayed-credit rate parameters at t, for
  the forward claiming factor. The data-year factor uses the statutory FRA and
  credit rate, because the data-year amount was paid under the law of d;
- COLA, across-the-board and payable-share levers, which
  ``social_security_retirement`` still applies after this projection.

Records outside Stage 1 stay on the reported route:

- records with no reported amount in d, or whose age in d or t is under 62;
- records reaching 62 before 1983;
- records that also report survivor, dependent or disability benefits in d,
  where the retirement amount does not identify an own-worker PIA;
- records linked to another worker, or with a supplied computation year;
- records with a calculated source in d or t;
- a supplied claim age outside 62 to 70.

The early-retirement reduction uses the statutory 5/9 and 5/12 percent a month,
not the ``reduction_rates`` parameter, so a reform to those rates does not move
Stage 1. PIA and benefit amounts are not truncated to the dime: this is a
population approximation, as in the PIA-ratio lever.
"""

from datetime import date
from fractions import Fraction

import numpy as np
from policyengine_core.periods import YEAR
from policyengine_core.periods import period as to_period

from policyengine_us.tools.social_security.cola import (
    cola_factor,
    read_parameter_events,
)
from policyengine_us.tools.social_security.household import (
    attainment_month,
    claiming_factor,
    full_retirement_age_months,
    month_string,
)
from policyengine_us.tools.social_security.parameters import (
    bend_points_at,
    formula_path_at,
)
from policyengine_us.tools.social_security.pia import compute_pia, has_active_reform
from policyengine_us.tools.social_security_benefit_levers import (
    SocialSecurityBenefitSource,
)

PREFIX = "social_security_retirement"
FIRST_ELIGIBILITY_YEAR = 1983
EARLIEST_CLAIM_MONTHS = 744
LATEST_CLAIM_MONTHS = 840
FACTORS = (0.9, 0.32, 0.15)


def data_year(simulation):
    """The earliest year with a supplied reported retirement amount, or None.

    Only that variable's own inputs count. Other inputs, such as an earnings
    history or a lookback income, can start in a different year.
    """
    holder = simulation.get_holder(f"{PREFIX}_reported")
    years = [
        known.start.year
        for known in holder.get_input_periods(simulation.branch_name)
        if known.unit == YEAR and known.size == 1
    ]
    return min(years) if years else None


def _cohort_birth(eligibility_year):
    # January 2 puts the proxy birth date in its calendar-year cohort
    # (GN 00302.400: an age is attained the day before the birthday).
    return date(int(eligibility_year) - 62, 1, 2)


def statutory_claim_months(eligibility_year, data_year_age):
    """Default claim age: the cohort's statutory FRA, or the record's age in
    the data year if younger, since a recipient then had already claimed.

    A record that ages keeps its cohort and so its claim age. A record that
    keeps its age moves to a later cohort and claims at that cohort's FRA.
    The default does not respond to a reform of the FRA parameter.
    """
    fra = full_retirement_age_months(_cohort_birth(eligibility_year))
    return int(min(max(12 * int(data_year_age), EARLIEST_CLAIM_MONTHS), fra))


def data_year_claiming_factor(eligibility_year, claim_months):
    """Statutory factor for the data-year amount, with delayed credits fully
    entered, as the PIA-ratio lever reads annual survey amounts."""
    birth = _cohort_birth(eligibility_year)
    claim = attainment_month(birth, int(claim_months))
    return claiming_factor(
        birth, month_string(claim), month_string((claim // 12 + 1) * 12)
    )


def parameter_claiming_factor(fra_months, credit_rate, claim_months):
    """The same factor from a full retirement age and delayed-credit rate.

    42 USC 402(q): 5/9 percent for each of the first 36 months before FRA and
    5/12 percent for each further month. 42 USC 402(w): the cohort's annual
    credit rate for each year after FRA, up to age 70.
    """
    fra = int(fra_months)
    claim = int(claim_months)
    if claim < fra:
        early = fra - claim
        return (
            1
            - min(early, 36) * Fraction(1, 180)
            - max(early - 36, 0) * Fraction(1, 240)
        )
    credits = max(0, min(claim, LATEST_CLAIM_MONTHS) - fra)
    return 1 + credits * Fraction(str(credit_rate)) / 12


def _baseline_inverse(pia, first, second):
    first_pia = FACTORS[0] * first
    second_pia = first_pia + FACTORS[1] * (second - first)
    return np.where(
        pia <= first_pia,
        pia / FACTORS[0],
        np.where(
            pia <= second_pia,
            first + (pia - first_pia) / FACTORS[1],
            second + (pia - second_pia) / FACTORS[2],
        ),
    )


def _baseline_pia(aime, first, second):
    return (
        FACTORS[0] * np.minimum(aime, first)
        + FACTORS[1] * np.clip(aime - first, 0, second - first)
        + FACTORS[2] * np.maximum(aime - second, 0)
    )


def projection_basis(person, period):
    """Which records Stage 1 projects, and their data-year inputs."""
    n = person.count
    t = period.start.year
    d = data_year(person.simulation)
    basis = dict(
        modeled=np.zeros(n, dtype=bool),
        data_year=d,
        assumed_claim_age=np.zeros(n, dtype=bool),
    )
    if d is None or d > t:
        return basis
    then = to_period(d)
    amount = np.asarray(person(f"{PREFIX}_reported", then), dtype=float)
    if np.any(~np.isfinite(amount) | (amount < 0)):
        raise ValueError(
            "Reported Social Security benefits must be finite and nonnegative"
        )
    reported = SocialSecurityBenefitSource.reported
    sources_reported = (person(f"{PREFIX}_source", then) == reported) & (
        person(f"{PREFIX}_source", period) == reported
    )
    age_then = np.floor(person("age", then)).astype(int)
    age_now = np.floor(person("age", period)).astype(int)
    eligibility_then = d - age_then + 62
    eligibility_now = t - age_now + 62
    mixed = np.zeros(n, dtype=bool)
    for other in ("survivors", "dependents", "disability"):
        mixed |= person(f"social_security_{other}_reported", then) > 0
    linked = person(f"{PREFIX}_worker_id", then) != ""
    supplied_year = (person(f"{PREFIX}_worker_eligibility_year", then) > 0) | (
        person("social_security_worker_computation_year", then) > 0
    )
    supplied_claim = np.asarray(person(f"{PREFIX}_claim_age_months", then), dtype=int)
    usable_claim = (supplied_claim == 0) | (
        (supplied_claim >= EARLIEST_CLAIM_MONTHS)
        & (supplied_claim <= LATEST_CLAIM_MONTHS)
    )
    modeled = (
        sources_reported
        & (amount > 0)
        & (age_then >= 62)
        & (age_now >= 62)
        & (eligibility_then >= FIRST_ELIGIBILITY_YEAR)
        & (eligibility_now >= FIRST_ELIGIBILITY_YEAR)
        & ~mixed
        & ~linked
        & ~supplied_year
        & usable_claim
    )
    basis.update(
        modeled=modeled,
        amount=amount,
        age_then=age_then,
        age_now=age_now,
        eligibility_then=eligibility_then,
        eligibility_now=eligibility_now,
        supplied_claim=supplied_claim,
        assumed_claim_age=modeled & (supplied_claim == 0),
    )
    return basis


def _claim_months(basis, index, eligibility):
    supplied = basis["supplied_claim"][index]
    if supplied:
        return int(supplied)
    return statutory_claim_months(eligibility, basis["age_then"][index])


def project_reported_retirement(person, period, parameters):
    """Stage 1 annual amounts and data-year PIA equivalents for each person.

    Records outside Stage 1 get zero in both arrays.
    """
    basis = projection_basis(person, period)
    n = person.count
    projected = np.zeros(n)
    data_year_pia = np.zeros(n)
    modeled = basis["modeled"]
    if not np.any(modeled):
        return projected, data_year_pia
    d, t = basis["data_year"], period.start.year
    index = np.flatnonzero(modeled)
    e_then = basis["eligibility_then"][index]
    e_now = basis["eligibility_now"][index]

    social_security = parameters.gov.ssa.social_security(f"{t}-01-01")
    fra_scale = social_security.full_retirement_age_by_birth_year
    credit_scale = social_security.retirement_age_adjustment.delayed_retirement
    factor_then = np.empty(len(index))
    factor_now = np.empty(len(index))
    cache_then, cache_now = {}, {}
    for k, i in enumerate(index):
        months_then = _claim_months(basis, i, e_then[k])
        months_now = _claim_months(basis, i, e_now[k])
        key = (int(e_then[k]), months_then)
        if key not in cache_then:
            cache_then[key] = float(data_year_claiming_factor(*key))
        factor_then[k] = cache_then[key]
        key = (int(e_now[k]), months_now)
        if key not in cache_now:
            cohort = key[0] - 62
            cache_now[key] = float(
                parameter_claiming_factor(
                    fra_scale.calc(cohort),
                    credit_scale.credit_rates.calc(cohort),
                    months_now,
                )
            )
        factor_now[k] = cache_now[key]

    events_then = read_parameter_events(parameters, d)
    events_now = read_parameter_events(parameters, t)
    nawi = parameters.gov.ssa.nawi
    cohorts = {}
    for year in np.unique(np.concatenate([e_then, e_now])):
        year = int(year)
        first, second = bend_points_at(parameters, year)
        cohorts[year] = dict(
            bends=(float(first), float(second)),
            nawi=float(nawi(f"{year - 2}-01-01")),
        )

    def per_cohort(years, value):
        return np.array([value(int(year)) for year in years], dtype=float)

    cola_then = {
        int(year): float(cola_factor(int(year), f"{d}-12", events_then))
        for year in np.unique(e_then)
    }
    cola_now = {
        int(year): float(cola_factor(int(year), f"{t}-12", events_now))
        for year in np.unique(e_now)
    }
    pia_then = basis["amount"][index] / (
        12 * factor_then * per_cohort(e_then, cola_then.get)
    )
    aime_then = _baseline_inverse(
        pia_then,
        per_cohort(e_then, lambda year: cohorts[year]["bends"][0]),
        per_cohort(e_then, lambda year: cohorts[year]["bends"][1]),
    )
    aime_now = (
        aime_then
        * per_cohort(e_now, lambda year: cohorts[year]["nawi"])
        / per_cohort(e_then, lambda year: cohorts[year]["nawi"])
    )
    pia_now = _baseline_pia(
        aime_now,
        per_cohort(e_now, lambda year: cohorts[year]["bends"][0]),
        per_cohort(e_now, lambda year: cohorts[year]["bends"][1]),
    )
    for year in np.unique(e_now):
        year = int(year)
        path, mode = formula_path_at(parameters, year, t)
        if not has_active_reform(path, year, t, mode):
            continue
        for k in np.flatnonzero(e_now == year):
            pia_now[k] = float(
                compute_pia(
                    float(aime_now[k]),
                    year,
                    path,
                    t,
                    mode,
                    bend_points=cohorts[year]["bends"],
                    round_result=False,
                )
            )
    projected[index] = 12 * pia_now * per_cohort(e_now, cola_now.get) * factor_now
    data_year_pia[index] = pia_then
    return projected, data_year_pia
