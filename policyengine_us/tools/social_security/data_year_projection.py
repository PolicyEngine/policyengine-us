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
ages held fixed this cancels in b_t / b_d. C(E, y) multiplies the COLAs
effective each December from E through y - 1, the COLAs in a year-y payment
(42 USC 415(i)). f is the claiming factor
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
``projection_basis`` and ``social_security_retirement_base``):

- a negative or non-finite data-year amount, a negative data year, and a
  data-year amount without a data year raise;
- where the dataset holds d, a data-year amount in t that differs from the
  record's data-year amount stored for d raises: the amount reported in d is
  one number in every year's file;
- a record with a data-year amount and a public retirement amount for the
  scoring year raises, unless its reported input in d equals the data-year
  amount, as in a dataset extended from its data year (only the input in d
  is compared). A dataset that holds d (extended, multi-year, or an annual
  family carrying its history from d) can therefore store both forms, which
  this check accepts under either switch setting; with the switch on, a
  dataset run still needs the reweighting marker below. A standalone year
  file for t holds no input for d, so it must store each record in one form;
- a record stored only in data-year form raises if it is not projected
  (the switch is off, or Stage 1 does not cover it);
- with the switch on, a record that Stage 1 covers in the scoring year and
  that has a public retirement amount but no data-year amount raises;
- a record with an earlier data year whose age is held fixed stands in for a
  later cohort in t, so a calendar-year input it holds in t belongs to d:
  ``birth_year``, a component's worker eligibility, entitlement or first COLA
  year, ``social_security_worker_computation_year``, or a household
  calculator birth, eligibility, entitlement or death date or year (fixed for
  all years). It raises, whatever the switch, since the PIA-ratio and
  joint-COLA levers read those inputs. A record that ages may carry them.
  Where ``age`` has no input for d, as in a household situation or a year
  file, a record reads as fixed-age; a situation that ages a record gives its
  age for d. Only records with a data-year amount are checked: a
  survivor-only record, or a retirement record stored only in public form,
  is not;
- with the switch on, a dataset run that would project a record from an
  earlier data year raises unless its household's ``projected_year_reweighted``
  is true for t: without reweighting to projected population totals, projected
  retirement benefits fall below the total that the other components follow.
  The marker holds only in a year whose file sets it. Household situations
  have no weights and are exempt.

Every other attribute (source, worker links, supplied years, claim age) is
read in the scoring year; other benefits are read in t, and in d where the
dataset holds d. The age in d is the record's age in d
where ``age`` has inputs for d and that age is consistent with its age in t
(no older, and at most t - d + 1 years younger); otherwise it is the age in t,
since a projected-year file holds ages fixed. Ages must be single years: a
top-coded 80 or 85 would put every such record in one cohort. The size of
that error depends on the ages behind the top code and is not measured here.

Under current law b_t equals b_d when t equals d. Reforms move b_t through:

- the PIA formula path at (E_t, t), the same path the PIA-ratio lever reads.
  Under a formula reform that is not proportional this is an approximation:
  annual receipt does not identify the PIA level the reform acts on;
- the full retirement age (FRA) and delayed-credit rate parameters at t, for
  the forward claiming factor. The data-year factor uses the statutory FRA and
  credit rate, because the data-year amount was paid under the law of d;
- COLA, across-the-board and payable-share levers, which
  ``social_security_retirement`` still applies after this projection.

Claiming convention. Stage 1 needs a convention, not an imputed claim age.
The statute fixes the factor for a claim month, not the month a later cohort
claims in, so every convention is an assumption. Without a supplied claim
age (``statutory_claim_months``), claim months are the lesser of 12 times
the record's age in d and the statutory FRA of the record's cohort in each
year (E_d in d, E_t in t). A record that ages keeps its claim age; a
fixed-age record claims at the later cohort's FRA, or at its age in d if
younger. The claiming factor is 1 in d and in t for every record 67 or older
in d, the highest FRA. From data years 2021 on, those are the only records at
or above their own cohort's FRA in d; from earlier data years, a record at its
own cohort's FRA but below a later cohort's keeps its claim months and gets a
factor below 1 in t. The convention is close to holding the claiming factor
at each age. From a 2024 data year the two differ only at ages 65 and 66,
whose 1959 and 1958 cohorts have an FRA of 66 and 10 or 8 months, against 66
and 10 months (1959) or 67 (1960 and later) for the later cohort. A supplied
claim age is held in months. Holding claim months for every
record is a named sensitivity: in a fixed-age projection a later cohort with a
higher FRA claims further before it and gets a lower factor. Against holding
the factor at each age, it lowers the average projected benefit by about 2.2
to 2.4 percent by 2029 and 4.5 to 4.6 percent by 2036 (inferred, not a model
run, from Trustees 2024 populations, recipiency rising from 0.2 at 62 to 0.9
at 70 and over, and two assumed claim-age mixes: one gives mean growth of
1.172 against 1.198 by 2029, 1 - 1.172 / 1.198 = 2.2 percent, and 1.429
against 1.496 by 2036, 4.5 percent; the other 2.4 and 4.6 percent). The
convention is a choice to settle before the switch defaults on.

Records outside Stage 1 stay on the reported route. There every component
keeps the benefits-per-capita growth that dataset extension applies to all
four; nothing re-solves that factor against a smaller total. Outside Stage 1:

- records whose age in d or t is under 62, or that reach 62 before 1983;
- records whose data year is later than the scoring year;
- records that report a survivor, dependent or disability benefit in t, or
  in d where the dataset holds d. Such a mixed record stays on the reported
  route for every component, since its retirement amount does not identify an
  own-worker PIA;
- records linked to another worker, or with a supplied eligibility or
  computation year (a fixed-age record from an earlier data year with such a
  year raises instead, above);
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
on the reported route. For the beneficiaries the Act raised, amounts from
data years before 2025 are pre-Act, and the projection carries that
reduction forward. The Act applies to benefits payable for months after
December 2023 and its retroactive payments went out in 2025, so for those
beneficiaries an amount reported for 2025 can include back pay and overstate
twelve months of benefits.

A data year must describe the record the same way in every route. A record
with a survivor, dependent or disability amount in d is mixed only where the
dataset holds d, so a year file for t that drops that amount would project it
alone but not in its family; year files store such records in public form.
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
from policyengine_us.tools.period_branch import has_input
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


def _data_year_age(person, period, year, mask):
    """Each record's age in t and in its data year.

    The age in d is the record's input for d where ``age`` has one and it is
    consistent with the age in t (no older, and at most t - d + 1 years
    younger); otherwise the age in t, since a projected-year file holds ages
    fixed.
    """
    t = period.start.year
    age_now = np.floor(person("age", period)).astype(int)
    age_then = age_now.copy()
    age_years = _input_years(person.simulation, "age")
    for y in np.unique(year[mask]):
        y = int(y)
        if y == t or y not in age_years:
            continue
        age_y = np.floor(person("age", to_period(y))).astype(int)
        consistent = (age_y <= age_now) & (age_y >= age_now - (t - y) - 1)
        age_then = np.where(mask & (year == y) & consistent, age_y, age_then)
    return age_now, age_then


# Calendar-year inputs the Social Security levers read: input-only years
# (zero when not supplied), and the household calculator's dates (fixed for
# all years, empty when not supplied). birth_year, which has a formula, is
# checked only where it is an input.
CALENDAR_YEAR_INPUTS = tuple(
    f"social_security_{component}_{field}"
    for component in ("retirement", "survivors", "dependents", "disability")
    for field in ("worker_eligibility_year", "entitlement_year", "first_cola_year")
) + (
    "social_security_worker_computation_year",
    "ss_calculator_eligibility_year",
    "ss_calculator_worker_birth_year",
    "ss_calculator_death_year",
)
CALENDAR_DATE_INPUTS = (
    "ss_calculator_birth_date",
    "ss_calculator_worker_birth_date",
    "ss_calculator_entitlement_month",
    "ss_calculator_death_date",
)


def _supplied_dates(values):
    """Whether each date input holds a date: a nonempty string. None, NaN and
    empty strings or bytes count as missing."""

    def supplied(value):
        if isinstance(value, bytes):
            value = value.decode()
        return isinstance(value, str) and bool(value.strip())

    return np.array(
        [supplied(value) for value in np.asarray(values, dtype=object)],
        dtype=bool,
    )


def _carried_calendar_inputs(person, period, year, stored):
    """Fixed-age records from an earlier data year that hold a calendar-year
    input in t, which belongs to d."""
    t = period.start.year
    earlier = stored & (year < t)
    if not np.any(earlier):
        return earlier
    age_now, age_then = _data_year_age(person, period, year, earlier)
    calendar = np.zeros(person.count, dtype=bool)
    if has_input(person.simulation, "birth_year", period):
        calendar |= np.asarray(person("birth_year", period)) > 0
    for name in CALENDAR_YEAR_INPUTS:
        calendar |= np.asarray(person(name, period)) > 0
    for name in CALENDAR_DATE_INPUTS:
        if has_input(person.simulation, name, period):
            calendar |= _supplied_dates(person(name, period))
    return earlier & (age_then == age_now) & calendar


def check_data_year_inputs(person, period):
    """Validate the data-year inputs and return the records stored only in
    data-year form, which the reported route cannot pay.

    Raises, whatever the switch, for:

    - a negative or non-finite data-year amount, or a negative data year;
    - a data-year amount without a data year;
    - a data-year amount that differs from the record's data-year amount
      stored for its data year, where the dataset holds that year;
    - a record that holds a data-year amount and a different public amount
      for the scoring year. A public amount counts as the same when the
      record's reported input in its data year equals its data-year amount,
      as in a dataset extended from that year; only the input in the data
      year is compared. A public amount of zero counts as none;
    - a fixed-age record from an earlier data year that holds a calendar-year
      input in the scoring year.

    The checks cost nothing when no record has a data-year input.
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
    t = period.start.year
    amount_years = _input_years(person.simulation, f"{PREFIX}_data_year_reported")
    changed = np.zeros(n, dtype=bool)
    for y in np.unique(year[stored & (year < t)]):
        y = int(y)
        if y not in amount_years:
            continue
        then = to_period(y)
        same_year = np.asarray(person(f"{PREFIX}_data_year", then)) == y
        amount_then = np.asarray(person(f"{PREFIX}_data_year_reported", then))
        changed |= (year == y) & same_year & ~_same_amount(amount_then, amount)
    if np.any(changed):
        raise ValueError(
            f"{int(changed.sum())} records hold a Social Security retirement "
            f"data-year amount in {t} that differs from their data-year amount "
            "stored for the data year. The amount reported in the data year is "
            "the same in every year's file; do not uprate it."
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
    carried = _carried_calendar_inputs(person, period, year, stored)
    if np.any(carried):
        raise ValueError(
            f"{int(carried.sum())} records with an earlier Social Security "
            "retirement data year and an age held fixed carry a calendar-year "
            f"input in {t} (birth_year, a worker eligibility, entitlement, "
            "first COLA or computation year, or a household calculator date "
            "or year), which belongs to their data year. Store ages, not "
            "calendar years, for projected years, or give a record that ages "
            "its age for the data year."
        )
    return stored & ~public


def _cohort_birth(eligibility_year):
    # January 2 puts the proxy birth date in its calendar-year cohort
    # (GN 00302.400: an age is attained the day before the birthday).
    return date(int(eligibility_year) - 62, 1, 2)


def statutory_claim_months(eligibility_year, data_year_age):
    """Default claim age: the cohort's statutory FRA, or the record's age in
    the data year if younger, since a recipient then had already claimed.

    Called with each year's eligibility year and the age in d, so claim
    months are the lesser of 12 x the age in d and the cohort's FRA in
    months. A record that ages keeps its cohort and so its claim age. A
    record that keeps its age moves to a later cohort and claims at that
    cohort's FRA, or at its age in d if younger. The default does not respond
    to a reform of the FRA parameter.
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

    Runs ``check_data_year_inputs`` first. Then raises, with the switch on,
    for a record that Stage 1 covers in the scoring year and that has a
    public retirement amount but no data-year amount, since projecting
    nothing for it would be a silent no-op; and, on a dataset, for a record
    it would project from an earlier data year into a scoring year whose
    household is not marked ``projected_year_reweighted``.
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
        name = f"social_security_{other}_reported"
        mixed |= np.asarray(person(name, period)) > 0
        # An amount in the data year mixes the data-year retirement amount,
        # where the dataset holds that year.
        other_years = _input_years(person.simulation, name)
        for y in np.unique(year[stored & (year < t)]):
            if int(y) in other_years:
                then = np.asarray(person(name, to_period(int(y))))
                mixed |= (year == y) & (then > 0)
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
    _, age_then = _data_year_age(person, period, year, in_range)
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
    projecting = modeled & (year < t)
    if person.simulation.is_over_dataset and np.any(projecting):
        unmarked = projecting & ~np.asarray(
            person.household("projected_year_reweighted", period), dtype=bool
        )
        if np.any(unmarked):
            raise ValueError(
                f"{int(unmarked.sum())} records would be projected from an "
                "earlier Social Security retirement data year on a dataset "
                f"that does not declare {t} reweighted "
                "(projected_year_reweighted). Load projected years reweighted "
                "to projected population totals, or turn off "
                "gov.simulation.project_reported_social_security_retirement."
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
