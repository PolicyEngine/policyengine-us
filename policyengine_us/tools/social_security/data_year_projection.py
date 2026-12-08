"""Project reported retirement benefits from their data year by statute.

Stage 1 of rule-based Social Security projection, switched on by
``gov.simulation.project_reported_social_security_retirement``. A reported
annual retirement benefit in the data year d becomes an eligibility-cohort
primary insurance amount (PIA) equivalent, and that amount then follows the
benefit formula, cost-of-living adjustments (COLAs) and claiming factors in
the scoring year t, instead of growing with IRS SOI Social Security benefits
per capita (extended by CBO's total benefits series), as the reported route
does:

    PIA_d  = b_d / (12 * f_d * C(E_d, d))
    AIME_d = the unreformed PIA formula inverted at E_d's bend points
    AIME_t = AIME_d * NAWI(E_t - 2) / NAWI(E_d - 2)
    b_t    = 12 * PIA(AIME_t; E_t, t) * C(E_t, t) * f_t

E = year - age + 62 is the year the record reaches 62, read separately in d
and in t. b_d is read as twelve full months at the data year's benefit level,
so a record whose entitlement began during d, or whose benefits the earnings
test withheld, gets a PIA equivalent below its PIA; under current law with
ages held fixed this cancels in b_t / b_d. C(E, y) multiplies the COLAs effective each December from E through
y - 1, the COLAs in a year-y payment (42 USC 415(i)). f is the claiming factor
(42 USC 402(q), 402(w)). Bend points and average indexed monthly earnings
(AIME) both index to the national average wage index NAWI(E - 2)
(42 USC 415(a)(1)(B), 415(b)(3)), so the PIA formula is homogeneous of degree
one in them, up to the rounding of published bend points. A record whose age
stays fixed between d and t therefore keeps its place in a later cohort's
wage-indexed distribution. A record that ages keeps its cohort and gets COLAs.

The data year d and the amount b_d come only from two inputs stored under
names distinct from the public retirement amount,
``social_security_retirement_data_year`` and
``social_security_retirement_data_year_reported``. A file for any year (the
data year itself, a dataset extended from it, or a standalone projected-year
file) carries both. The projection never infers d from which years hold
inputs: a standalone year file would then give d = t and silently project
nothing. It fails closed instead (``check_data_year_inputs``,
``projection_basis``):

- a data-year amount without a data year raises;
- a record with a data-year amount and a public retirement amount for the
  scoring year raises, unless its reported input in d equals the data-year
  amount, as in a dataset extended from its data year (only the input in d
  is compared). A year file holds no input for d, so it must store each
  record in one form;
- a record stored only in data-year form raises if it is not projected
  (the switch is off, or Stage 1 does not cover it);
- with the switch on, a record that Stage 1 covers in the scoring year and
  that has a public retirement amount but no data-year amount raises.

Every other attribute (source, other benefits, worker links, supplied years,
claim age) is read in the scoring year. The age in d is the record's age in d
where ``age`` has inputs for d and that age is consistent with its age in t
(no older, and at most t - d + 1 years younger); otherwise it is the age in t,
since a projected-year file holds ages fixed. Ages must be single years: a
top-coded 80 or 85 would put every such record in one cohort.

Under current law b_t equals b_d when t equals d. Reforms move b_t through:

- the PIA formula path at (E_t, t), the same path the PIA-ratio lever reads.
  Under a formula reform that is not proportional this is an approximation:
  annual receipt does not identify the PIA level the reform acts on;
- the full retirement age (FRA) and delayed-credit rate parameters at t, for
  the forward claiming factor. The data-year factor uses the statutory FRA and
  credit rate, because the data-year amount was paid under the law of d;
- COLA, across-the-board and payable-share levers, which
  ``social_security_retirement`` still applies after this projection.

Without a supplied claim age, a record claims at its cohort's statutory FRA,
or at its data-year age if younger. For a record at or above FRA in d that
holds the claiming factor at each age; below FRA it holds the claim age in
months. A supplied claim age is held in months, so in a fixed-age projection a
later cohort with a higher FRA claims further before it and gets a lower
factor. That is an assumption, not statute. Across the population it lowers
the average projected benefit by about 2.2 to 2.4 percent by 2029 and 4.5 to
4.6 percent by 2036 against holding the factor at each age (inferred, not a
model run, from Trustees 2024 populations, recipiency rising from 0.2 at 62
to 0.9 at 70 and over, and two assumed claim-age mixes: one gives mean growth
of 1.172 against 1.198 by 2029, 1 - 1.172 / 1.198 = 2.2 percent, and 1.429
against 1.496 by 2036, 4.5 percent; the other 2.4 and 4.6 percent).

Records outside Stage 1 stay on the reported route. There every component
keeps the benefits-per-capita growth that dataset extension applies to all
four; nothing re-solves that factor against a smaller total. Outside Stage 1:

- records whose age in d or t is under 62, or that reach 62 before 1983;
- records whose data year is later than the scoring year;
- records that report a survivor, dependent or disability benefit in t. Such
  a mixed record stays on the reported route for every component, since its
  retirement amount does not identify an own-worker PIA;
- records linked to another worker, or with a supplied eligibility or
  computation year;
- records with a calculated source;
- a supplied claim age outside 62 to 70, or above the record's age in d.

The early-retirement reduction uses the statutory 5/9 and 5/12 percent a month,
not the ``reduction_rates`` parameter, so a reform to those rates does not move
Stage 1; nor does a reform to the maximum delayed-credit years, since claim
ages stop at 70 (42 USC 402(w)). PIA and benefit amounts are not truncated
to the dime: this is a population approximation, as in the PIA-ratio lever.
Law changes between d and t outside the formula path carry b_d's treatment
forward: an amount the windfall elimination provision reduced in d stays
reduced after its repeal (Social Security Fairness Act, Pub. L. 118-273), as
on the reported route.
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


def _input_years(simulation, name):
    holder = simulation.get_holder(name)
    return {
        known.start.year
        for known in holder.get_input_periods(simulation.branch_name)
        if known.unit == YEAR and known.size == 1
    }


def _same_amount(a, b):
    return np.abs(a - b) <= np.maximum(0.01, 1e-6 * np.abs(b))


def check_data_year_inputs(person, period):
    """Validate the data-year inputs and return the records stored only in
    data-year form, which the reported route cannot pay.

    Raises for a negative or non-finite data-year amount, a data-year amount
    without a data year, and a record that holds a data-year amount and a
    different public amount for the scoring year. A public amount counts as
    the same when the record's reported input in its data year equals its
    data-year amount, as in a dataset extended from that year; only the input
    in the data year is compared. A public amount of zero counts as none.
    These checks hold whatever the switch, and cost nothing when no record has
    a data-year input.
    """
    n = person.count
    year = np.asarray(person(f"{PREFIX}_data_year", period), dtype=int)
    amount = np.asarray(person(f"{PREFIX}_data_year_reported", period), dtype=float)
    if not (np.any(year != 0) or np.any(amount != 0)):
        return np.zeros(n, dtype=bool)
    if np.any(~np.isfinite(amount) | (amount < 0)) or np.any(year < 0):
        raise ValueError(
            "Social Security retirement data-year amounts must be finite and "
            "nonnegative, and data years nonnegative"
        )
    stored = amount > 0
    if np.any(stored & (year == 0)):
        raise ValueError(
            f"{int((stored & (year == 0)).sum())} records store a Social "
            "Security retirement data-year amount without "
            "social_security_retirement_data_year."
        )
    public = np.asarray(person(f"{PREFIX}_reported", period), dtype=float) > 0
    both = stored & public
    if np.any(both):
        same = np.zeros(n, dtype=bool)
        reported_years = _input_years(person.simulation, f"{PREFIX}_reported")
        for y in np.unique(year[both]):
            if int(y) not in reported_years:
                continue
            reported_then = person(f"{PREFIX}_reported", to_period(int(y)))
            same |= (year == y) & _same_amount(np.asarray(reported_then), amount)
        conflict = both & ~same
        if np.any(conflict):
            raise ValueError(
                f"{int(conflict.sum())} records hold a Social Security "
                "retirement data-year amount and a different public amount for "
                f"{period.start.year}. Store one: "
                "social_security_retirement_data_year with "
                "social_security_retirement_data_year_reported, or "
                "social_security_retirement."
            )
    return stored & ~public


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
    """Which records Stage 1 projects, and their data-year inputs.

    Raises, with the switch on, for a record that Stage 1 covers in the
    scoring year and that has a public retirement amount but no data-year
    amount: projecting nothing for it would be a silent no-op.
    """
    check_data_year_inputs(person, period)
    n = person.count
    t = period.start.year
    year = np.asarray(person(f"{PREFIX}_data_year", period), dtype=int)
    amount = np.asarray(person(f"{PREFIX}_data_year_reported", period), dtype=float)
    stored = (year > 0) & (amount > 0)
    age_now = np.floor(person("age", period)).astype(int)
    eligibility_now = t - age_now + 62
    mixed = np.zeros(n, dtype=bool)
    for other in ("survivors", "dependents", "disability"):
        mixed |= np.asarray(person(f"social_security_{other}_reported", period)) > 0
    linked = person(f"{PREFIX}_worker_id", period) != ""
    supplied_year = (
        np.asarray(person(f"{PREFIX}_worker_eligibility_year", period)) > 0
    ) | (np.asarray(person("social_security_worker_computation_year", period)) > 0)
    supplied_claim = np.asarray(person(f"{PREFIX}_claim_age_months", period), int)
    usable_claim = (supplied_claim == 0) | (
        (supplied_claim >= EARLIEST_CLAIM_MONTHS)
        & (supplied_claim <= LATEST_CLAIM_MONTHS)
    )
    covered = (
        (person(f"{PREFIX}_source", period) == SocialSecurityBenefitSource.reported)
        & (age_now >= 62)
        & (eligibility_now >= FIRST_ELIGIBILITY_YEAR)
        & ~mixed
        & ~linked
        & ~supplied_year
        & usable_claim
    )
    public = np.asarray(person(f"{PREFIX}_reported", period), dtype=float) > 0
    missing = covered & public & ~stored
    if np.any(missing):
        raise ValueError(
            f"{int(missing.sum())} records have a Social Security retirement "
            "amount that the data-year projection covers but no "
            "social_security_retirement_data_year and "
            "social_security_retirement_data_year_reported. Store the data "
            "year with the data-year amount, or turn off "
            "gov.simulation.project_reported_social_security_retirement."
        )
    in_range = stored & (year <= t)
    age_then = age_now.copy()
    age_years = _input_years(person.simulation, "age")
    for y in np.unique(year[in_range]):
        y = int(y)
        if y == t or y not in age_years:
            continue
        age_y = np.floor(person("age", to_period(y))).astype(int)
        consistent = (age_y <= age_now) & (age_y >= age_now - (t - y) - 1)
        age_then = np.where(in_range & (year == y) & consistent, age_y, age_then)
    eligibility_then = year - age_then + 62
    # A record paid in d claimed by the end of its age in d.
    claimed_by_then = (supplied_claim == 0) | (supplied_claim <= 12 * age_then + 11)
    modeled = (
        in_range
        & covered
        & (age_then >= 62)
        & (eligibility_then >= FIRST_ELIGIBILITY_YEAR)
        & claimed_by_then
    )
    return dict(
        modeled=modeled,
        data_year=year,
        amount=amount,
        age_then=age_then,
        age_now=age_now,
        eligibility_then=eligibility_then,
        eligibility_now=eligibility_now,
        supplied_claim=supplied_claim,
        assumed_claim_age=modeled & (supplied_claim == 0),
    )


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
    t = period.start.year
    index = np.flatnonzero(modeled)
    d = basis["data_year"][index]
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

    # Each data year's COLAs are read under the law of that year.
    events_then = {int(y): read_parameter_events(parameters, int(y)) for y in set(d)}
    cola_then = {
        (int(e), int(y)): float(cola_factor(int(e), f"{y}-12", events_then[int(y)]))
        for e, y in set(zip(e_then, d))
    }
    cola_now = {
        int(year): float(cola_factor(int(year), f"{t}-12", events_now))
        for year in np.unique(e_now)
    }
    cola_in_data_year = np.array(
        [cola_then[(int(e), int(y))] for e, y in zip(e_then, d)], dtype=float
    )
    pia_then = basis["amount"][index] / (12 * factor_then * cola_in_data_year)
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
