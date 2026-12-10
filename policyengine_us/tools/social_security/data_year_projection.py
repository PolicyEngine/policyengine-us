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
wage-indexed distribution. A record whose age advances by t - d keeps its
cohort and gets COLAs.

The data year d and the amount b_d come only from two inputs stored under
names distinct from the public retirement amount,
``social_security_retirement_data_year`` and
``social_security_retirement_data_year_reported``. A file for any year (the
data year itself, a dataset extended from it, or a standalone projected-year
file) carries both. The projection never infers d from which years hold
inputs: a standalone year file would then give d = t and silently project
nothing. The record's age in d is
``social_security_retirement_data_year_age`` where supplied, and its age in
t otherwise, since a projected-year file holds ages fixed; a record that ages
between d and t supplies it. The projection never reads ages in d from
``age`` inputs for d: in a household situation, a person without one reads
the default age that another person's input fills in. Ages must be single
years: a top-coded 80 or 85 would put every such record in one cohort. The
size of that error depends on the ages behind the top code and is not
measured here.

The projection fails closed (``check_dataset_input``,
``check_stored_at_use``, ``check_compound_retirement_source``,
``check_data_year_inputs``, ``projection_basis`` and
``social_security_retirement_base``):

- a dataset that stores a Stage 1 output raises as it loads. So does one
  that stores a final override of the public amount for any year while it
  stores a data-year input for any year, or for a year in which the switch is
  on: ``social_security_retirement`` beside
  ``social_security_retirement_reported`` as it loads,
  ``social_security_retirement`` set after loading, or
  ``social_security_retirement_base``. An override counts in every calendar
  year its period touches, whatever its unit or length. A final override
  pays without the projection and these checks. The same inputs raise again
  as they are calculated, so the check also holds for inputs that Core's own
  ``Simulation`` stores and for a switch turned on after loading (a reform
  Core applies after loading, or ``apply_reform``). Stores and requests are
  compared under the key core stores them under, so twelve months from
  January, or a year from January 15, is the calendar year. In a household
  situation, a stored Stage 1 output raises as it is calculated, and so does
  a final override beside a data-year input stored for any period, whatever
  the override's value or key (``check_stored_at_use``), and as the
  projection reads it (``stored_retirement_override``): core pays an
  override, and an omitted entry that it fills with zero when another
  person stores one, without the projection or these checks. Without
  data-year inputs a household's annual override pays as before; one for
  more than a year raises with the switch on (below);
- a multi-year retirement amount, which Core answers from a multi-year
  reported total, or a multi-year public amount or benefit base stored for
  exactly that period, without running the projection or these checks,
  raises in any calendar year it spans with the switch on, and beside any
  data-year input. With the switch off and no data-year input it pays as
  before;
- a negative or non-finite data-year amount, a negative, fractional or
  non-finite data year or data-year age (both stored as floats, so that core
  does not truncate such a value to a valid one first; judged as core stores
  them, as 32-bit floats, so a value within float rounding of a whole number,
  such as 2024.00001, is that number, as in every float input), and a
  data-year amount or age without a data year raise. So
  does a dataset that stores a data year but no data-year amount for the
  scoring year or an earlier year (core does not carry a later input back,
  so the scoring year would read a zero): a data year without an amount
  keeps a record on the reported route only where the dataset says so, a
  zero amount, beside the column. The check is by column, not by record;
- a data-year input stored for a period other than a calendar year raises
  as it is stored, whatever the switch (``check_data_year_input_period``):
  core carries an input for twelve months from another month, or for
  several years, into later calendar years, where the checks below, which
  count calendar-year inputs, would not compare it. So does a data-year
  input with a masked entry (``check_data_year_input_value``): core stores
  it as it is, and every read returns the value under the mask;
- where the dataset holds d, a data-year amount in t that differs from the
  record's data-year amount stored for d raises, a zero included: the amount
  reported in d is one number in every year's file. On a dataset, for a
  record whose data year d is earlier than t, so does a data year,
  data-year amount or data-year age (the age in that year where none is
  supplied) in t that differs from the record's in any other year the
  dataset holds from d on, later years included. Only t is compared with
  each other year, not two other years with each other, and a year whose
  file gives the record no data year is not compared;
- a data-year age above the age in t, or below it by more than t - d + 1,
  raises; for a data year equal to t, so does any data-year age other than
  the age in t. On a dataset that stores ages for years from d to t, so does
  a stored age that does not fit: other than the data-year age (the age in t
  where none is supplied) in d, or, after d, outside the range from the
  data-year age to the age in t (other than the age in t where none is
  supplied). A dataset that ages records must say so;
- a record with a data-year amount and a public retirement amount for the
  scoring year raises, unless its reported input in d is positive and equals
  the data-year amount, as in a dataset extended from its data year (only the
  input in d is compared). A dataset that holds d (extended, multi-year, or
  an annual family carrying its history from d) can therefore store both
  forms, which this check accepts under either switch setting; with the
  switch on, a dataset run still needs the reweighting marker below. A
  standalone year file for t holds no input for d, so it must store each
  record in one form. A record with a data year and a negative or
  non-finite public amount for t raises too;
- a record stored only in data-year form raises if it is neither projected
  nor grown (the switch is off, its data year is later than t, or it has a
  sibling benefit in d);
- with the switch on, a record that Stage 1 covers in the scoring year and
  that has a public retirement amount but no data year raises. A data year
  without a data-year amount keeps a record on the reported route: a
  standalone year file stores so a record that was mixed in d, where the
  engine cannot see d;
- a record from an earlier data year whose cohort moves between d and t
  stands in for a different cohort in t, so a calendar-year input it holds
  in t belongs to d: ``birth_year`` other than t minus the age in t, a
  component's worker eligibility, entitlement or first COLA year,
  ``social_security_worker_computation_year``, or a household calculator
  birth, eligibility, entitlement or death date or year (fixed for all
  years). It raises, whatever the switch, since the PIA-ratio and joint-COLA
  levers read those inputs. The cohort moves unless the age advances by
  exactly t - d: a fixed-age record moves t - d cohorts, and one whose age
  advances by other than t - d moves by the difference. A record whose age
  advances by t - d may carry calendar years. Only records with a data year
  are checked: a survivor-only record, or a retirement record stored only in
  public form, is not;
- with the switch on, a dataset run that would project a record from an
  earlier data year raises unless its household's ``projected_year_reweighted``
  is an input for t itself and true: without reweighting to projected
  population totals by age and sex, projected retirement benefits fall below
  the total that the other components follow. Extension drops the marker from
  the years it generates, and neither a value carried from an earlier year's
  input nor an input for another period (a month, a run of months, or twelve
  months from another month) counts. Household situations have no weights
  and are exempt. Whatever the switch, a marker input that is missing or
  not true or false for a household raises as a dataset or ``set_input``
  stores it, for any period
  (``check_reweighting_marker_input``), since core would cast NaN, as a
  merge leaves it, to true. A household situation's builder casts each value
  first, but situations do not read the marker;
- with the switch on, any run, a dataset or a household situation, raises
  before it projects a record into a period that core does not store as a
  calendar year, such as twelve months from July. The projection's
  arithmetic is for calendar years (t is the period's start year), the
  checks above compare inputs stored for calendar years, which core carries
  into such a period beside any input stored for it, and only a calendar
  year's marker input declares its weights reweighted. Twelve months from
  January, or a year from January 15, reads the calendar year's key and is
  judged as that year. Stored inputs read for the scoring period (the marker,
  and the other benefits that make a record mixed) count under the key core
  reads that period from.

Every lookup of which years hold an input (the data-year inputs, the
reported amount, ages, other benefits, calendar dates and the marker) counts
as a read of that variable. On a branch, an input stored after a calculation
therefore drops the result and the checks run again, as they do for an input
whose value the calculation read. A root simulation keeps results it has
already calculated when an input changes, for every variable (core drops
dependent results only on a branch), so on a root these checks run for a
result calculated after its inputs are stored, not for one calculated
before. Store data-year inputs before calculating, or on a branch.

On a multi-year dataset, core builds the people and their groups from the
dataset's first year and sets every year's arrays by row position, whatever
that year's IDs say, as it does for every variable. The checks that compare
years (the data-year amount, data year and data-year age across years,
stored ages, and other benefits in d) therefore compare rows, so such a
dataset must keep one row order in every year. Nothing here checks that.

Every other attribute (source, worker links, supplied years, claim age) is
read in the scoring year; other benefits are read in t, and in d where the
dataset holds d.

Under current law b_t equals b_d when t equals d. Reforms move b_t through:

- the PIA formula path at (E_t, t), the same path the PIA-ratio lever reads.
  That lever's factor is one for a projected record, so the path applies
  once. Under a formula reform that is not proportional this is an
  approximation: annual receipt does not identify the PIA level the reform
  acts on;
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
year (E_d in d, E_t in t). A record whose age advances by t - d keeps its
claim age; a fixed-age record claims at the later cohort's FRA, or at its
age in d if younger. Under current law the claiming factor is 1 in d and in t for every
record 67 or older in d, the highest FRA. From data years 2021 on, those are
the only records at or above their own cohort's FRA in d; from earlier data
years, a record at or above its own cohort's FRA whose 12 times age is below
a later cohort's FRA claims at 12 times its age in d and gets a factor below
1. In a fixed-age projection the convention is close to holding the claiming
factor at each age. From a 2024 data year the two differ only at ages 65 and
66, whose 1959 and 1958 cohorts have an FRA of 66 and 10 or 8 months, against
66 and 10 months (1959) or 67 (1960 and later) for the later cohort. A record
whose age advances by other than t - d also moves cohort, and its factor can
change with the cohort's FRA: one aged 64 in 2024 and 66 in 2025 moves from
the 1960 cohort to the 1959 cohort and claims 34 months before its FRA in t,
against 36 in d. A supplied claim age is held in months. Holding claim
months for every record is a named sensitivity: in a fixed-age projection a
later cohort with a higher FRA claims further before it and gets a lower
factor. Against holding
the factor at each age, it lowers the average projected benefit by about 2.2
to 2.4 percent by 2029 and 4.5 to 4.6 percent by 2036 (inferred, not a model
run, from Trustees 2024 populations, recipiency rising from 0.2 at 62 to 0.9
at 70 and over, and two assumed claim-age mixes: one gives mean growth of
1.172 against 1.198 by 2029, 1 - 1.172 / 1.198 = 2.2 percent, and 1.429
against 1.496 by 2036, 4.5 percent; the other 2.4 and 4.6 percent). The
convention is a choice to settle before the switch defaults on.

Records outside Stage 1 that have a positive data-year amount from a data
year d <= t and no survivor, dependent or disability benefit in d grow by the
average retired-worker benefit instead (``grow_from_data_year``):

    b_t = b_d * A(t - 1) / A(d - 1)

where A(y) is the average monthly retired-worker benefit on December 31 of y,
SSA's actual where published (from 2022) and CBO's February 2026 projection
after it, through 2036 (``RETIRED_WORKER_AVERAGES``); a December average
includes the COLA first paid that January, as C(E, y) does. Where d < t and
December d - 1 or t - 1 lies outside those years, the record raises; where
d = t it pays b_d. Average growth carries the change in the
mix of retired workers, as a fixed-age record standing in for a later cohort
needs, but not the growth in beneficiaries per person that the per-capita
factor carries. Such a record keeps the reported route's COLA, across-the-board
and payable-share levers. The PIA-ratio lever does not run for it, as for a
projected record: it infers from the public amount, which a record stored only
in data-year form lacks, so the factor would depend on the form a dataset
stores, and a PIA formula reform leaves a grown record unchanged. A record with
a sibling benefit in d stays on the reported route: a year file for t cannot
see d, so it stores such a record without a data-year amount (below), and a
dataset that holds d must pay it the same way. Other records outside Stage 1
stay on the reported route too, with the benefits-per-capita growth that
dataset extension applies to all four components, and the survivor, dependent
and disability components keep that growth for every record; nothing re-solves
a factor against a smaller total. Outside Stage 1:

- records whose age in d or t is under 62, or that reach 62 before 1983;
- records whose data year is later than the scoring year, which do not grow
  either: stored only in data-year form, such a record raises;
- records with a survivor, dependent or disability benefit in t, or in d
  where the dataset holds d: a reported amount, a final override of the
  public amount, a stored benefit base, or a calculated source. Such a mixed
  record's retirement amount does not identify an own-worker PIA. Mixed in
  t, it grows; mixed in d, it stays on the reported route;
- records with a data year and no data-year amount;
- records linked to another worker, or with a supplied eligibility or
  computation year (a record from an earlier data year whose cohort moves
  raises instead, above);
- records with a calculated source, which pay the calculator's amount and do
  not grow;
- a supplied claim age outside 62 to 70, or after the last month of the
  record's year of age in d (12 x age + 11 months; one after that month of
  the age in t leaves a record uncovered).

The early-retirement reduction uses the statutory 5/9 and 5/12 percent a month,
not the ``reduction_rates`` parameter, so a reform to those rates does not move
Stage 1; nor does a reform to the maximum delayed-credit years, since claim
ages stop at 70 (42 USC 402(w)). The statute rounds AIME down to the dollar
(42 USC 415(e)(2)), the PIA down to the dime at eligibility and after each
COLA (415(a)(1)(A), 415(i)(2)(A)(ii)) and the monthly benefit down to the
dollar (415(g)); Stage 1 rounds none of them: this is a population
approximation.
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
with a survivor, dependent or disability benefit in d is mixed only where the
dataset holds d, so a year file for t that drops that benefit would project
it alone but not in its family; year files store such a record with its data
year and no data-year amount, which keeps it on the reported route in both.
"""

from datetime import date
from fractions import Fraction
from functools import lru_cache, reduce
from pathlib import Path

import numpy as np
import yaml
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import ETERNITY, MONTH, YEAR
from policyengine_core.periods import period as to_period
from policyengine_core.simulations.simulation import _untraced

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
from policyengine_us.tools.period_branch import _input_keys, has_input
from policyengine_us.tools.social_security.pia import compute_pia, has_active_reform
from policyengine_us.tools.social_security_benefit_levers import (
    SocialSecurityBenefitSource,
)

PREFIX = "social_security_retirement"
FIRST_ELIGIBILITY_YEAR = 1983
EARLIEST_CLAIM_MONTHS = 744
LATEST_CLAIM_MONTHS = 840
FACTORS = (0.9, 0.32, 0.15)


def _record_presence_read(simulation, name):
    """Count a lookup of which periods hold an input of ``name`` as a read.

    The lookup reads no value, so core records nothing, and a branch that
    later stores ``name`` for a period the checks skipped would keep a result
    calculated without it. Recorded as derived from other periods (core's
    ``StoreHistory.record_derived`` keeps the earliest number), an input
    stored on a branch for any period of ``name`` drops every value numbered
    from here on, as core does after carrying an input over.
    """
    simulation._get_store_history().record_derived(name, next_sequence_number())


def _storage_key(holder, period):
    """The period core stores and reads ``holder``'s values under for
    ``period`` (``Holder._storage_period``). Twelve months from the first of
    a month share the key of a year from that month, and a period from a
    later day shares the key of one from the first of its month. So twelve
    months from January read and write the calendar year's value, and a year
    from January 15 reads it; core refuses to store or cache a value for a
    year from a later day (``check_storable``), so such a request returns a
    value only once the calendar year holds one, and then that value. The
    checks compare these keys, never a period as it was requested: the
    stored inputs, the scoring period (``projection_basis``) and the inputs
    read for it (``_stored_for``). The one exception is the abolition lookup
    in ``check_stored_at_use``, which reads the period as requested, as core
    does."""
    return holder._storage_period(period)


def _calendar_year(key):
    """Whether ``key`` is a calendar year: the one period form the checks
    count as a year that holds an input (``_input_years``), the data-year
    inputs may be stored for (``check_data_year_input_period``) and any run,
    on a dataset or a household situation, may project into
    (``projection_basis``). Core carries an input for any other period, such
    as twelve months from July or two years, into later calendar years, and
    accepts a request for twelve months from another month."""
    key = to_period(key)
    return key.unit == YEAR and key == to_period(key.start.year)


def _stored_keys(holder, period):
    """The keys core stores a ``set_input`` for ``period`` under. Core hands
    a period to the variable's ``set_input`` helper only when the variable
    has one and the period's unit differs from its definition period
    (``Holder.set_input``). Otherwise, whatever the period's length, core
    stores it under its own storage key, so an input for two years of a
    yearly variable stays under ``year:2023:2``. The helper stores it under
    each period of the variable's unit from its start, so six months from
    March of a yearly variable are stored under the year from March, which
    reaches into the next calendar year. The helper skips a period that
    already holds an input, so on a second store this may be a superset."""
    period = to_period(period)
    variable = holder.variable
    unit = variable.definition_period
    if (
        not variable.set_input
        or period.unit == unit
        or unit not in (YEAR, MONTH)
        or period.unit == ETERNITY
    ):
        return {_storage_key(holder, period)}
    stop = period.start.offset(period.size, period.unit)
    keys = set()
    sub = period.start.period(unit)
    while sub.start < stop:
        keys.add(_storage_key(holder, sub))
        sub = sub.offset(1)
    return keys


def _input_years(simulation, name):
    """The calendar years that hold an input of ``name`` this branch reads,
    counted as a read (``_record_presence_read``). An input for another
    period is not counted (``_calendar_year``); the data-year inputs refuse
    one as it is stored, so for them this counts every input."""
    _record_presence_read(simulation, name)
    holder = simulation.get_holder(name)
    return {
        known.start.year
        for known in holder.get_input_periods(simulation.branch_name)
        if _calendar_year(known)
    }


def _has_inputs(simulation, name):
    """Whether any period of ``name`` holds an input this branch reads,
    counted as a read (``_record_presence_read``)."""
    _record_presence_read(simulation, name)
    holder = simulation.get_holder(name)
    return bool(holder.get_input_periods(simulation.branch_name))


def _has_input_by(simulation, name, period):
    """Whether an input of ``name`` this branch reads starts no later than
    ``period``, so core reads it there or carries it there (a later input
    does not carry back), counted as a read (``_record_presence_read``)."""
    _record_presence_read(simulation, name)
    start = to_period(period).start
    return any(
        known.start <= start
        for known in simulation.get_holder(name).get_input_periods(
            simulation.branch_name
        )
    )


def _has_input(simulation, name, period):
    """``has_input`` for the key core stores ``period``'s input under
    (``_storage_key``), counted as a read (``_record_presence_read``)."""
    _record_presence_read(simulation, name)
    return has_input(
        simulation, name, _storage_key(simulation.get_holder(name), period)
    )


def _stored_for(simulation, name, period):
    """Whether this branch reads an input of ``name`` stored under the key
    core reads ``period`` from (``_storage_key``), counted as a read
    (``_record_presence_read``). For a calendar year this is
    ``year in _input_years(...)``; for twelve months from July it is the
    input stored for that period, which core pays there. Unlike
    ``_has_input``, a public input routed to its source branch does not
    count."""
    _record_presence_read(simulation, name)
    holder = simulation.get_holder(name)
    return _storage_key(holder, period) in holder.get_input_periods(
        simulation.branch_name
    )


def _whole_numbers(person, name, period):
    """``name`` for ``period`` as whole numbers: the data year and the
    data-year age. Both are stored as floats, so that core does not truncate
    an invalid input to a valid one before it is checked (a data-year age of
    -0.5 to zero, which means not supplied, or a data year of 2024.5 to
    2024); a negative, fractional, non-finite or too large value raises.
    Too large means above the largest 32-bit integer, which a cast to int
    could otherwise turn into a valid or a missing value. It judges the
    value core stores, a 32-bit float: one within float rounding of a whole
    number (2024.00001, or 70.000001) is that number here, as in every float
    input, age included."""
    raw = np.asarray(person(name, period), dtype=float)
    bad = (
        ~np.isfinite(raw)
        | (raw < 0)
        | (raw != np.floor(raw))
        | (raw > np.iinfo(np.int32).max)
    )
    if np.any(bad):
        raise ValueError(
            f"{int(bad.sum())} records store a negative, fractional, too large "
            f"or non-finite {name} for {to_period(period)}: Social Security "
            "retirement data years and data-year ages must be nonnegative "
            "whole numbers."
        )
    return raw.astype(int)


def _same_amount(a, b):
    """Equal within a cent, or one part in a million of ``b``. Zero is the
    routing sentinel (a data year with a zero amount stays on the reported
    route), so zero matches only zero, before any tolerance applies."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    return ((a == 0) == (b == 0)) & (
        np.abs(a - b) <= np.maximum(0.01, 1e-6 * np.abs(b))
    )


DATA_YEAR_INPUTS = (
    f"{PREFIX}_data_year",
    f"{PREFIX}_data_year_reported",
    f"{PREFIX}_data_year_age",
)
# Stage 1's outputs. A stored one would freeze the projection against reforms
# or route records around the checks below.
PROJECTION_OUTPUTS = frozenset(
    {
        f"{PREFIX}_projected",
        f"{PREFIX}_projected_from_data_year",
        f"{PREFIX}_data_year_pia",
        f"{PREFIX}_projection_assumed_claim_age",
        f"{PREFIX}_grown",
        f"{PREFIX}_grown_from_data_year",
    }
)
# The average monthly retired-worker benefit on December 31 of each year:
# SSA's, for each December it has published, then CBO's February 2026
# baseline projection. CBO's tables label 2025 a projection too, so SSA's
# December 2025 average takes precedence over it.
RETIRED_WORKER_AVERAGES = (
    "calibration.gov.ssa.social_security.average_monthly_benefit.retired_workers",
    "calibration.gov.cbo.oasdi.oasi.average_monthly_benefit.retired_workers",
)
_PUBLIC_TWINS = (PREFIX, f"{PREFIX}_reported")
# Stored, this replaces the formula that applies Stage 1 and runs its checks.
_BASE = f"{PREFIX}_base"


_DATA_YEAR_REASON = "beside data-year inputs"
_SWITCH_REASON = (
    "while gov.simulation.project_reported_social_security_retirement is on"
)
# Stored, each of these pays without the projection or its checks.
CHECKED_AT_USE = PROJECTION_OUTPUTS | {PREFIX, _BASE}


def _switch_on(simulation, period):
    # Untraced, as core reads parameters for its own checks: a check is not a
    # read by the formula being traced.
    parameters = _untraced(
        simulation.tax_benefit_system.parameters(to_period(period).start)
    )
    return bool(parameters.gov.simulation.project_reported_social_security_retirement)


def _last_year(period):
    """The calendar year a period ends in, or 9999 for one that ends after
    it. Core stores a period such as ``day:9999-12-31:2``, but its ``stop``
    is a date past 9999, which Python cannot build."""
    try:
        return min(period.stop.year, date.max.year)
    except (OverflowError, ValueError):
        return date.max.year


def _switched_years(simulation, period):
    """The calendar years with the projection on (as on their January 1)
    that a period touches, whatever its unit or length: twelve months from
    July, or a run of months, reach into the next calendar year, where core
    may read the input. A period that starts after January 1, such as a
    stored twelve months from July, is also checked at its start, for a
    switch turned on during its first year, and an eternity period at its
    start only. ``check_stored_at_use`` passes a request's storage key, so a
    request for a year from January 15 is checked as the calendar year, on
    January 1. Core reads no parameter after the year 9999, so a period that
    reaches past it is checked up to 9999, whose value a parameter keeps
    from then on."""
    period = to_period(period)
    if period.unit == ETERNITY:
        return [period] if _switch_on(simulation, period) else []
    last = _last_year(period)
    switched = [
        year
        for year in range(period.start.year, last + 1)
        if _switch_on(simulation, year)
    ]
    if (
        not switched
        and period.start != to_period(period.start.year).start
        and _switch_on(simulation, period)
    ):
        switched = [period]
    return switched


def _projection_output(name, source="Dataset"):
    return ValueError(
        f"{source} supplies {name}, an output of the Social Security "
        "retirement data-year projection. Store "
        "social_security_retirement_data_year and "
        "social_security_retirement_data_year_reported instead."
    )


def _final_override(years, reason, source="Dataset"):
    return ValueError(
        f"{source} stores a final override of social_security_retirement for "
        f"{years} {reason}: social_security_retirement with "
        "social_security_retirement_reported, social_security_retirement set "
        "after loading, or social_security_retirement_base. A final override "
        "pays without the projection and skips the data-year checks; store "
        "social_security_retirement_reported instead."
    )


def check_compound_retirement_source(simulation, period):
    """Refuse a multi-year retirement total that would skip Stage 1.

    Core answers a multi-year request for social_security_retirement from an
    exact multi-year reported total, or an exact multi-year benefit base,
    times the annual levers (tools/social_security_periods.py), and from a
    public amount stored for exactly that period, which
    ``check_stored_at_use`` brings here in a household situation. That route
    never runs the retirement base formula, which projects records and runs
    the data-year checks.
    Refuse it in any calendar year it touches with the projection on, and
    beside any data-year input, which the checks validate whatever the
    switch. With the switch off and no data-year input it returns, so that
    route pays as before. The lookups count as reads, so a branch that later
    stores a data-year input drops what this let through and checks again.
    """
    period = to_period(period)
    switched = _switched_years(simulation, period)
    stored = [name for name in DATA_YEAR_INPUTS if _has_inputs(simulation, name)]
    if not (switched or stored):
        return
    reason = (
        "gov.simulation.project_reported_social_security_retirement is on "
        f"in {switched[0]}"
        if switched
        else f"{stored[0]} is stored"
    )
    raise ValueError(
        f"A multi-year social_security_retirement amount for {period} pays "
        f"without the data-year projection or its checks, but {reason}. "
        "Supply annual amounts and request each year."
    )


def check_dataset_input(simulation, name, period):
    """Raise for a dataset input that would bypass the data-year checks.

    A dataset must not store a Stage 1 output. Nor may it store a final
    override of the retirement amount, which pays without the projection or
    its checks, while it stores a data-year input for any period (core
    carries those forward into later years) or while the projection is on:

    - the public amount beside its ``_reported`` twin, as a dataset loads;
    - the public amount set after loading, which stays visible as a final
      override (a public amount stored while loading moves to its source
      branch, where the reported route reads it);
    - ``social_security_retirement_base``.

    ``set_input`` calls this on datasets before each store, so whichever of
    those inputs comes last raises. Each store is judged under every key core
    stores it under (``_stored_keys``), as the stored inputs are: an input
    for two years of a yearly amount under ``year:2023:2`` itself, so a
    public amount and its reported twin for those years form a pair. An
    override counts in every calendar year its period touches, whatever its
    unit or length. An input core ignores, for a neutralized variable or a
    period after the variable's end, changes nothing and is not checked; a
    neutralized override, or a neutralized twin, counts for nothing. ``check_stored_at_use`` checks the same inputs again
    as they are calculated, in a household situation too, where Stage 1 outputs
    and an override beside a data-year input raise the same way.
    """
    if name in PROJECTION_OUTPUTS:
        raise _projection_output(name)
    watched = _PUBLIC_TWINS + DATA_YEAR_INPUTS + (_BASE,)
    if name not in watched:
        return
    variable = simulation.tax_benefit_system.get_variable(name)
    if variable.is_neutralized or (
        variable.end is not None and to_period(period).start.date > variable.end
    ):
        # Core stores nothing for this input (``Holder.set_input``,
        # ``Simulation.set_input``), so the stored inputs, checked as each
        # was stored, stay as they were.
        return
    from policyengine_us.tools.social_security_inputs import (
        _SOURCE_BRANCH,
        _initial_social_security_writes,
    )

    periods = {other: set() for other in watched}
    for input_name, branch_name, input_period in _input_keys(simulation):
        # A public amount routed to its source branch is no final override.
        if input_name in periods and not branch_name.startswith(_SOURCE_BRANCH):
            periods[input_name].add(input_period)
    # Core records each stored input under its storage key; compare the
    # pending store under the keys core will store it under.
    periods[name] |= _stored_keys(simulation.get_holder(name), period)
    public, reported = _PUBLIC_TWINS
    # Core pays a neutralized variable's default (``Holder.get_array``), so
    # inputs stored before a reform neutralized it count for nothing, and a
    # neutralized twin forms no pair. An abolition is dated, and is judged
    # as the override is calculated (``check_stored_at_use``).
    for other in watched:
        if simulation.tax_benefit_system.get_variable(other).is_neutralized:
            periods[other] = set()
    if _initial_social_security_writes.get() is None:
        overrides = set(periods[public])
    else:
        overrides = periods[public] & periods[reported]
    overrides |= periods[_BASE]
    if not overrides:
        return
    data_year = any(periods[other] for other in DATA_YEAR_INPUTS)
    switched = {each for each in overrides if _switched_years(simulation, each)}
    if not (data_year or switched):
        return
    years = ", ".join(
        sorted(str(each) for each in (overrides if data_year else switched))
    )
    raise _final_override(years, _DATA_YEAR_REASON if data_year else _SWITCH_REASON)


def _boolean_entry(entry):
    if isinstance(entry, (bool, np.bool_)):
        return True
    return isinstance(entry, (int, float, np.integer, np.floating)) and entry in (0, 1)


def check_reweighting_marker_input(value, period):
    """Raise for a ``projected_year_reweighted`` input that is not true or
    false for every household.

    Core checks only numeric inputs for NaN, and its cast to a boolean turns
    NaN, as a merge leaves it, into true, which would declare that household
    reweighted; None, which it turns into false, is rejected too. A masked
    entry counts as missing. The store hook in
    ``tools/social_security_inputs.py`` calls this on the raw value before
    core stores it, whatever the switch, for a dataset load and for
    ``set_input`` and for any period: the marker has no ``set_input`` helper,
    which would cast the value first. Core's situation builder casts each
    value before storing it (``Variable.check_set_value``: NaN or a
    non-empty string becomes true; None or an empty string becomes false);
    household situations never read the marker. A boolean array, zeros and ones, and a single true or false pass.
    """
    raw = np.asarray(value)
    if raw.dtype.kind == "b":
        bad = np.zeros(raw.shape, dtype=bool)
    elif raw.dtype.kind in "iuf":
        bad = ~np.isin(raw, (0, 1))
    else:
        bad = np.array([not _boolean_entry(entry) for entry in raw.ravel()], dtype=bool)
    if np.ma.isMaskedArray(value):
        # np.asarray drops the mask: a masked entry is missing.
        bad = np.ravel(bad) | np.ravel(np.ma.getmaskarray(value))
    if np.any(bad):
        raise ValueError(
            f"{int(np.sum(bad))} households have a missing or non-boolean "
            f"projected_year_reweighted for {period}; store true or false for "
            "every household."
        )


def check_data_year_input_period(holder, period):
    """Raise for a data-year input stored for a period other than a calendar
    year (``_calendar_year``), judged on the key core stores it under
    (``_storage_key``).

    Core carries an input for twelve months from another month, or for
    several years, into later calendar years, where the history checks,
    which count calendar-year inputs only (``_input_years``), would not
    compare it. The store hook in ``tools/social_security_inputs.py`` calls
    this for every store of a data-year input, whatever the switch and on
    every loader. Core's ``set_input`` helpers store an input for months
    under the years that start with them, so one for twelve months from
    January is the calendar year, and one for twelve months from July is
    refused.
    """
    key = _storage_key(holder, period)
    if _calendar_year(key):
        return
    raise ValueError(
        f"{holder.variable.name} is stored for {key}, which is not a calendar "
        "year. Store data-year inputs for calendar years: core carries an "
        "input for another period into later years, where the data-year "
        "checks do not see it."
    )


def check_data_year_input_value(holder, period, value):
    """Raise for a data-year input with a masked entry, as the marker check
    does (``check_reweighting_marker_input``).

    Core stores a masked array as it is, and every read (``np.asarray``)
    drops the mask and reads the value under it, so a masked data year,
    data-year amount or data-year age would project from a hidden value.
    Core's NaN check reads through the mask too. The store hook in
    ``tools/social_security_inputs.py`` calls this with the raw value,
    whatever the switch and on every loader; core's ``set_input`` helpers
    keep the mask. A masked array with no masked entry passes.
    """
    if not np.ma.isMaskedArray(value):
        return
    masked = np.ma.getmaskarray(value)
    if np.any(masked):
        raise ValueError(
            f"{int(np.sum(masked))} records have a masked "
            f"{holder.variable.name} for {period}; a masked entry is missing. "
            "Store a value for every record: zero for none."
        )


def _core_ignores(simulation, name, period):
    """Whether core returns ``name``'s default for ``period`` before any
    stored value: the variable is neutralized, or abolished for the period
    as requested (``Simulation._calculate``)."""
    if simulation.tax_benefit_system.get_variable(name).is_neutralized:
        return True
    try:
        parameters = _untraced(
            simulation.tax_benefit_system.parameters(to_period(period))
        )
        return bool(parameters.gov.abolitions[name])
    except Exception:
        return False


def check_stored_at_use(simulation, name, period):
    """Raise as ``name`` is calculated for ``period`` where its stored input
    would pay without the projection and its checks.

    On a dataset or in a household situation:

    - a stored Stage 1 output raises, whatever the switch;
    - a final override of the retirement amount
      (``social_security_retirement`` that the source routing left visible,
      or ``social_security_retirement_base``) raises while a data-year input
      is stored for any period, whatever its value and its key.

    On a dataset, such an override also raises while the switch is on
    (``_switched_years``) in a calendar year that the storage key of
    ``period`` touches. In a household situation it does so for a key longer
    than a year (``check_compound_retirement_source``), which pays without
    the projection in every year it spans; an annual override pays as
    before.

    ``check_dataset_input`` judges each dataset store against the policy and
    inputs of that moment, and only ``SPMSimulationMixin.set_input`` calls
    it. This runs at use, so it also covers a switch turned on after the
    inputs were stored (``apply_reform``, or the reform core applies after
    loading a dataset into a supplied system), inputs that core's own
    ``Simulation`` stores, and household situations. A store made while a
    dataset or a situation is still loading, when a public amount may yet
    move to its source branch, is judged after loading. Input presence is
    judged under the key core reads the request from (``_storage_key``):
    twelve months from January, or a year from January 15, read the calendar
    year's stored input. The switch is judged on that key too, as on January
    1 of each year it touches: core returns the key's stored value for such a
    request, the same as for the calendar year, and cannot calculate a value
    for a year that starts on a later day (``check_storable``), so a switch
    turned on after January 1 does not change what such a request pays.
    Abolition and neutralization are judged as core judges them
    (``_core_ignores``), on the period as requested: a year from January 15
    is judged on January 15, so an abolition from January 1 to January 9
    exempts a request for the calendar year, for which core pays its
    default, and not one for the year from January 15, for which core pays
    the stored value.
    """
    from policyengine_us.tools.social_security_inputs import (
        _initial_social_security_writes,
    )

    if _initial_social_security_writes.get() is not None:
        return
    holder = simulation.get_holder(name)
    key = _storage_key(holder, period)
    if key not in holder.get_input_periods(simulation.branch_name):
        return
    if _core_ignores(simulation, name, period):
        return
    over_dataset = getattr(simulation, "is_over_dataset", False)
    source = "Dataset" if over_dataset else "Household situation"
    if name in PROJECTION_OUTPUTS:
        raise _projection_output(name, source)
    # The lookups count as reads, so a branch that later stores a data-year
    # input drops what this check let through.
    data_year = any([_has_inputs(simulation, other) for other in DATA_YEAR_INPUTS])
    if data_year:
        raise _final_override(str(key), _DATA_YEAR_REASON, source)
    if over_dataset:
        if _switched_years(simulation, key):
            raise _final_override(str(key), _SWITCH_REASON, source)
    elif key.unit != YEAR or key.size != 1:
        check_compound_retirement_source(simulation, key)


def _data_year_age(person, period):
    """Each record's age in t and in its data year.

    The age in d is ``social_security_retirement_data_year_age`` where the
    record supplies it (above zero), and its age in t otherwise, since a
    projected-year file holds ages fixed. Ages in d are never read from
    ``age`` inputs for d: in a household situation, a person without one
    would read the default age that another person's input there fills in.
    """
    age_now = np.floor(person("age", period)).astype(int)
    supplied = _whole_numbers(person, f"{PREFIX}_data_year_age", period)
    return age_now, np.where(supplied > 0, supplied, age_now)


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
    """Whether each date input holds a date: a nonempty string, or a date
    object, which core keeps in these object-backed holders and the levers
    read through ``str``. None, NaN, NaT and empty strings or bytes count as
    missing."""

    def supplied(value):
        if isinstance(value, bytes):
            value = value.decode()
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, (date, np.datetime64)):
            # NaT, from numpy or pandas, is the one date unequal to itself.
            return not bool(value != value)
        return False

    return np.array(
        [supplied(value) for value in np.asarray(values, dtype=object)],
        dtype=bool,
    )


def _carried_calendar_inputs(person, period, year, tagged, age_now, age_then):
    """Records from an earlier data year whose cohort moves between d and t
    and that hold a calendar-year input in t, which belongs to d's cohort.

    The cohort moves unless the age advances by exactly t - d: a fixed-age
    record stands in for a cohort t - d years later, and a record whose age
    advances by other than t - d moves by the difference (one cohort earlier
    when it advances by t - d + 1). A ``birth_year`` equal to t
    minus the age in t belongs to t's cohort and does not count.
    """
    t = period.start.year
    moved = tagged & (year < t) & ((t - age_now) != (year - age_then))
    if not np.any(moved):
        return moved
    simulation = person.simulation
    calendar = np.zeros(person.count, dtype=bool)
    if _has_input(simulation, "birth_year", period):
        birth = np.asarray(person("birth_year", period))
        calendar |= (birth > 0) & (birth != t - age_now)
    for name in CALENDAR_YEAR_INPUTS:
        calendar |= np.asarray(person(name, period)) > 0
    for name in CALENDAR_DATE_INPUTS:
        if _has_input(simulation, name, period):
            calendar |= _supplied_dates(person(name, period))
    return moved & calendar


def check_data_year_inputs(person, period):
    """Validate the data-year inputs and return the records stored only in
    data-year form, which the reported route cannot pay.

    Raises, whatever the switch, for:

    - a negative or non-finite data-year amount, or a negative, fractional
      or non-finite data year or data-year age (``_whole_numbers``, which
      judges the 32-bit float core stores; both are stored as floats, so
      that core does not truncate such a value first);
    - a data-year amount or age without a data year, and a dataset with a
      data year but no data-year amount for t or an earlier year;
    - a data-year amount (zero included) on a record with a data year, or a
      positive data-year age, that t reads from an earlier year's input,
      which core carries forward, where that input predates the record's
      data year, or where that year does not give the record the same data
      year: the input describes the report its year gives;
    - a data-year amount that differs from the record's data-year amount
      stored for its data year, where the dataset holds that year, including
      an amount dropped to zero or raised from it (``_same_amount``);
    - a data-year age above the age in t, or below it by more than t - d + 1
      (other than the age in t when d equals t); and, on a dataset that
      stores ages for years from d to t, a stored age other than the
      data-year age (the age in t when none is supplied) in d, or outside the
      range from it to the age in t after d;
    - on a dataset, a data year, data-year amount or data-year age (the age
      in that year when none is supplied) that differs from the record's in
      any other year the dataset holds from d on, later years included,
      where that year's file gives the record a data year;
    - a record that holds a data-year amount and a different public amount
      for the scoring year. A public amount counts as the same when the
      record's reported input in its data year is positive and equals its
      data-year amount, as in a dataset extended from that year; only the
      input in the data year is compared. A public amount of zero counts as
      none;
    - a negative or non-finite public amount for the scoring year on a
      record with a data year, which the both-forms check would otherwise
      read as none;
    - a record from an earlier data year whose cohort moves between d and t
      and that holds a calendar-year input in the scoring year.

    The checks read no data-year array when no data-year input is stored for
    any period.
    """
    n = person.count
    simulation = person.simulation
    if not any(_has_inputs(simulation, name) for name in DATA_YEAR_INPUTS):
        # Each lookup counted as a read, so a branch that later stores a
        # data-year input drops this result, as it would after a read.
        return np.zeros(n, dtype=bool)
    year = _whole_numbers(person, f"{PREFIX}_data_year", period)
    amount = np.asarray(person(f"{PREFIX}_data_year_reported", period), dtype=float)
    supplied_age = _whole_numbers(person, f"{PREFIX}_data_year_age", period)
    if np.any(~np.isfinite(amount) | (amount < 0)):
        raise ValueError(
            "Social Security retirement data-year amounts must be finite and "
            "nonnegative"
        )
    stored = amount > 0
    tagged = year > 0
    untagged = (stored | (supplied_age > 0)) & ~tagged
    if np.any(untagged):
        raise ValueError(
            f"{int(untagged.sum())} records store a Social Security retirement "
            "data-year amount or age without social_security_retirement_data_year."
        )
    if (
        simulation.is_over_dataset
        and np.any(tagged)
        and not _has_input_by(simulation, f"{PREFIX}_data_year_reported", period)
    ):
        raise ValueError(
            "Dataset stores social_security_retirement_data_year but no "
            "social_security_retirement_data_year_reported for "
            f"{period.start.year} or an earlier year (core does not carry a "
            "later input back, so the scoring year would read a zero). A data "
            "year without an amount keeps a record on the reported route only "
            "beside that column: store the amount, zero for a record that "
            "stays on the reported route."
        )
    t = period.start.year
    earlier = tagged & (year < t)
    amount_years = _input_years(simulation, f"{PREFIX}_data_year_reported")
    # Core carries the latest earlier input into t, for every record. It
    # belongs to the report its own year gives, which cannot predate the data
    # year and must give the record t's data year: a carried amount on any
    # record with a data year (a zero keeps the record on the reported route),
    # and a carried positive age.
    for name, held, years in (
        (f"{PREFIX}_data_year_reported", tagged, amount_years),
        (
            f"{PREFIX}_data_year_age",
            supplied_age > 0,
            _input_years(simulation, f"{PREFIX}_data_year_age"),
        ),
    ):
        source = max((y for y in years if y <= t), default=t)
        if source == t or not np.any(held):
            continue
        year_then = _whole_numbers(person, f"{PREFIX}_data_year", to_period(source))
        moved = held & ((source < year) | (year_then != year))
        if np.any(moved):
            raise ValueError(
                f"{int(moved.sum())} records read their {name} for {t} from "
                f"the input for {source}, which core carries forward, but "
                f"their social_security_retirement_data_year for {t} is later "
                f"than {source}, or is not the one {source} gives them. "
                "Store the data-year amount and age in each year's file with "
                "its data year."
            )
    changed = np.zeros(n, dtype=bool)
    for y in np.unique(year[earlier]):
        y = int(y)
        if y not in amount_years:
            continue
        then = to_period(y)
        same_year = _whole_numbers(person, f"{PREFIX}_data_year", then) == y
        amount_then = np.asarray(person(f"{PREFIX}_data_year_reported", then))
        changed |= (year == y) & same_year & ~_same_amount(amount_then, amount)
    if np.any(changed):
        raise ValueError(
            f"{int(changed.sum())} records hold a Social Security retirement "
            f"data-year amount in {t} that differs from their data-year amount "
            "stored for the data year. The amount reported in the data year is "
            "the same in every year's file; do not uprate it."
        )
    age_now, age_then = _data_year_age(person, period)
    dated = tagged & (year <= t)
    # One year of slack for a birthday between the two reference dates,
    # except in the data year itself.
    lowest = age_now - (t - year) - (year < t)
    impossible = dated & ((age_then > age_now) | (age_then < lowest))
    if np.any(impossible):
        raise ValueError(
            f"{int(impossible.sum())} records give a Social Security retirement "
            f"data-year age above their age in {t}, below it by more than one "
            "year plus the years since their data year, or, for a data year of "
            f"{t}, other than their age in {t}."
        )
    if simulation.is_over_dataset and np.any(earlier):
        # Ages stored for any year from d to t must fit the data-year age:
        # equal to it in d, between it and the age in t after d. A record
        # without one is fixed-age, so its stored ages equal its age in t.
        supplied = supplied_age > 0
        differs = np.zeros(n, dtype=bool)
        for y in sorted(_input_years(simulation, "age")):
            held = earlier & (year <= y) & (y < t)
            if not np.any(held):
                continue
            stored_age = np.floor(person("age", to_period(y))).astype(int)
            later = np.where(
                supplied,
                (stored_age < age_then) | (stored_age > age_now),
                stored_age != age_now,
            )
            differs |= held & np.where(year == y, stored_age != age_then, later)
        if np.any(differs):
            raise ValueError(
                f"{int(differs.sum())} records have an age stored for a year "
                "from their Social Security retirement data year on that does "
                "not fit their data-year age "
                "(social_security_retirement_data_year_age, or their age in "
                f"{t} where that is not supplied): it must equal that age in "
                f"the data year and lie between it and their age in {t} later. "
                "Supply it for a record that ages."
            )
        # One past report: for a record whose data year d is earlier than t,
        # every other year the dataset holds from d on, later years included,
        # gives it the same data year, data-year amount and data-year age as
        # t (its age in that year where none is supplied). Only t is compared
        # with each other year. A year whose file gives the record no data
        # year is not compared.
        conflict = np.zeros(n, dtype=bool)
        for y in sorted(_input_years(simulation, f"{PREFIX}_data_year") - {t}):
            held = earlier & (year <= y)
            if not np.any(held):
                continue
            then = to_period(y)
            year_then = _whole_numbers(person, f"{PREFIX}_data_year", then)
            same = held & (year_then == year)
            conflict |= held & (year_then > 0) & (year_then != year)
            if y in amount_years:
                amount_then = np.asarray(
                    person(f"{PREFIX}_data_year_reported", then), dtype=float
                )
                conflict |= same & ~_same_amount(amount_then, amount)
            conflict |= same & (_data_year_age(person, then)[1] != age_then)
        if np.any(conflict):
            raise ValueError(
                f"{int(conflict.sum())} records hold a Social Security retirement "
                f"data year, data-year amount or data-year age in {t} that "
                "differs from the same record's in another year the dataset "
                "holds. They describe one past report: store the same data "
                "year, data-year amount and data-year age in every year's file "
                "(the data-year age is needed where ages advance)."
            )
    # A negative public amount compares as none below and would leave a
    # record in data-year form only, to be projected or grown; the factor
    # formula's own sign check does not run where the factor is stored or
    # abolished.
    public_amount = np.asarray(person(f"{PREFIX}_reported", period), dtype=float)
    negative = tagged & (~np.isfinite(public_amount) | (public_amount < 0))
    if np.any(negative):
        raise ValueError(
            f"{int(negative.sum())} records with a "
            "social_security_retirement_data_year hold a negative or non-finite "
            f"social_security_retirement_reported for {t}. Reported Social "
            "Security benefits must be finite and nonnegative."
        )
    public = public_amount > 0
    both = stored & public
    if np.any(both):
        same = np.zeros(n, dtype=bool)
        reported_years = _input_years(simulation, f"{PREFIX}_reported")
        for y in np.unique(year[both]):
            if int(y) not in reported_years:
                continue
            reported_then = np.asarray(person(f"{PREFIX}_reported", to_period(int(y))))
            same |= (
                (year == y) & (reported_then > 0) & _same_amount(reported_then, amount)
            )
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
    carried = _carried_calendar_inputs(person, period, year, tagged, age_now, age_then)
    if np.any(carried):
        raise ValueError(
            f"{int(carried.sum())} records from an earlier Social Security "
            "retirement data year, whose cohort moves because their age "
            "advances by other than the years since, carry a calendar-year "
            f"input in {t} (birth_year other than {t} minus their age, a "
            "worker eligibility, entitlement, first COLA or computation year, "
            "or a household calculator date or year), which belongs to their "
            "data year. Store ages, not calendar years, for projected years, "
            "or give a record that ages its data-year age."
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
    months. A record whose age advances by t - d keeps its cohort and so its
    claim age. A record that keeps its age moves to a later cohort and claims at that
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


def _sibling_benefits(person, period, *, stored_only=False):
    """Whether each record has a survivor, dependent or disability benefit in
    ``period``: a reported amount, a final override of the public amount, a
    stored benefit base, or a calculated source. With ``stored_only``, only
    inputs stored for the period count, as for a data year that the dataset
    holds. A stored input counts where core stores it under the key it reads
    ``period`` from (``_stored_for``): for a calendar year, an input for that
    year; for twelve months from July, a base stored for that period, which
    core pays there."""
    simulation = person.simulation
    mixed = np.zeros(person.count, dtype=bool)
    for other in ("survivors", "dependents", "disability"):
        public = f"social_security_{other}"
        reported = f"{public}_reported"
        if not stored_only or _stored_for(simulation, reported, period):
            mixed |= np.asarray(person(reported, period)) > 0
        # A final override (a public input the source routing left visible)
        # or a stored benefit base pays its own amount, whatever the reported
        # amount says. Only stored values count: the formulas behind both
        # select the source, which the reported-amount and source checks
        # here already read.
        for stored in (public, f"{public}_base"):
            if _stored_for(simulation, stored, period):
                mixed |= np.asarray(person(stored, period)) > 0
        source = f"{public}_source"
        if not stored_only or _stored_for(simulation, source, period):
            mixed |= person(source, period) != SocialSecurityBenefitSource.reported
    return mixed


# Stored for a period, each pays without a formula: core returns it for every
# record (``stored_retirement_override``).
_OVERRIDES = (PREFIX, _BASE)


def stored_retirement_override(simulation, period):
    """Whether a final override of the retirement amount that core pays is
    stored under the key core reads ``period`` from (``_stored_for``):
    ``social_security_retirement`` that the source routing left visible, or
    ``social_security_retirement_base``, neither neutralized nor abolished
    for ``period`` (``_core_ignores``). Core pays such an override and runs
    no formula behind it, so the projection covers no record in that period
    (``projection_basis``).

    Beside a data-year input stored for any period, raises, as
    ``check_stored_at_use`` does when the override is calculated, so the
    projection's outputs never describe a record that an override pays."""
    stored = [
        name
        for name in _OVERRIDES
        if _stored_for(simulation, name, period)
        and not _core_ignores(simulation, name, period)
    ]
    if stored:
        # Look up every data-year input, each a read (``_has_inputs``).
        if any([_has_inputs(simulation, name) for name in DATA_YEAR_INPUTS]):
            source = (
                "Dataset"
                if getattr(simulation, "is_over_dataset", False)
                else "Household situation"
            )
            key = _storage_key(simulation.get_holder(stored[0]), period)
            raise _final_override(str(key), _DATA_YEAR_REASON, source)
    return bool(stored)


def projection_basis(person, period):
    """Which records Stage 1 projects, which grow by the average
    retired-worker benefit instead (``grown``: on the reported route, with a
    data-year amount from d <= t and no sibling benefit in d), and their
    data-year inputs. The calendar-year and reweighting checks below cover
    both.

    Projects no record where a final override of the retirement amount that
    core pays is stored for the scoring period, and then runs no other check
    (``stored_retirement_override``, which raises for such an override beside
    data-year inputs).

    Otherwise runs ``check_data_year_inputs`` first. Then raises, with the switch on,
    for a record that Stage 1 covers in the scoring year and that has a
    public retirement amount but no data year, since projecting nothing for
    it would be a silent no-op; on any loader, for a record it would project
    into a scoring period that core does not store as a calendar year
    (``_storage_key``, ``_calendar_year``); and, on a dataset, for a record
    it would project from an earlier data year into a scoring year whose
    household is not marked ``projected_year_reweighted`` by an input for
    that year itself.
    """
    simulation = person.simulation
    if stored_retirement_override(simulation, period):
        nothing = np.zeros(person.count, dtype=bool)
        zeros = np.zeros(person.count)
        return dict(
            modeled=nothing,
            data_year=zeros,
            amount=zeros,
            age_then=zeros,
            age_now=zeros,
            eligibility_then=zeros,
            eligibility_now=zeros,
            supplied_claim=zeros,
            assumed_claim_age=nothing,
            grown=nothing,
        )
    check_data_year_inputs(person, period)
    t = period.start.year
    year = _whole_numbers(person, f"{PREFIX}_data_year", period)
    amount = np.asarray(person(f"{PREFIX}_data_year_reported", period), dtype=float)
    tagged = year > 0
    stored = tagged & (amount > 0)
    age_now, age_then = _data_year_age(person, period)
    eligibility_now = t - age_now + 62
    # A benefit in the data year mixes the data-year amount, where the dataset
    # holds that year.
    mixed_then = np.zeros(person.count, dtype=bool)
    for y in np.unique(year[tagged & (year < t)]):
        y = int(y)
        mixed_then |= (year == y) & _sibling_benefits(
            person, to_period(y), stored_only=True
        )
    mixed = _sibling_benefits(person, period) | mixed_then
    linked = person(f"{PREFIX}_worker_id", period) != ""
    supplied_year = (
        np.asarray(person(f"{PREFIX}_worker_eligibility_year", period)) > 0
    ) | (np.asarray(person("social_security_worker_computation_year", period)) > 0)
    supplied_claim = np.asarray(person(f"{PREFIX}_claim_age_months", period), int)
    usable_claim = (supplied_claim == 0) | (
        (supplied_claim >= EARLIEST_CLAIM_MONTHS)
        & (supplied_claim <= LATEST_CLAIM_MONTHS)
    )
    # A record aged a in whole years is at most 12a + 11 months old, the last
    # month of that year of age, so it cannot have claimed later than that.
    claim_by_now = (supplied_claim == 0) | (supplied_claim <= 12 * age_now + 11)
    reported_source = (
        person(f"{PREFIX}_source", period) == SocialSecurityBenefitSource.reported
    )
    covered = (
        reported_source
        & (age_now >= 62)
        & (eligibility_now >= FIRST_ELIGIBILITY_YEAR)
        & ~mixed
        & ~linked
        & ~supplied_year
        & usable_claim
        & claim_by_now
    )
    public = np.asarray(person(f"{PREFIX}_reported", period), dtype=float) > 0
    # A data year without a data-year amount keeps a record on the reported
    # route: a year file for t stores so a record that was mixed in d.
    missing = covered & public & ~tagged
    if np.any(missing):
        raise ValueError(
            f"{int(missing.sum())} records have a Social Security retirement "
            "amount that the data-year projection covers but no "
            "social_security_retirement_data_year. Store the data year with "
            "social_security_retirement_data_year_reported; for a record with "
            "a survivor, dependent or disability benefit in its data year, "
            "store the data year alone. Or turn off "
            "gov.simulation.project_reported_social_security_retirement."
        )
    in_range = stored & (year <= t)
    eligibility_then = year - age_then + 62
    # A record paid in d claimed by the last month of its year of age in d
    # (12a + 11 months).
    claimed_by_then = (supplied_claim == 0) | (supplied_claim <= 12 * age_then + 11)
    modeled = (
        in_range
        & covered
        & (age_then >= 62)
        & (eligibility_then >= FIRST_ELIGIBILITY_YEAR)
        & claimed_by_then
    )
    # Every other reported-route record with a data-year amount from d <= t
    # grows by the average retired-worker benefit (``grow_from_data_year``),
    # except one mixed in d: a year file for t cannot see d, so it stores such
    # a record without a data-year amount, on the reported route, and so must
    # every dataset.
    grown = in_range & reported_source & ~modeled & ~mixed_then
    # On every loader, judged on the key core stores and reads the scoring
    # period's inputs under. Core answers a request for twelve months from
    # July from inputs it carries in from calendar years, which the checks
    # above compare as calendar years, and only a calendar year's marker
    # input declares its weights reweighted. Twelve months from January, or
    # a year from January 15, read the calendar year's key. Core refuses to
    # cache a result for the latter, so such a request returns a value only
    # once the calendar year has been calculated, and then that year's.
    scoring_key = _storage_key(simulation.get_holder(f"{PREFIX}_data_year"), period)
    moved = modeled | grown
    if np.any(moved) and not _calendar_year(scoring_key):
        raise ValueError(
            f"{int(moved.sum())} records would be projected or grown from "
            "their Social Security retirement data year into "
            f"{to_period(period)} (from {to_period(period).start}), which is "
            "not a calendar year. The data-year projection scores calendar "
            "years only: its checks compare inputs stored for calendar years, "
            "which core carries into such a period, and on a dataset only a "
            "calendar year's projected_year_reweighted input declares its "
            "weights reweighted. Request a calendar year, or turn off "
            "gov.simulation.project_reported_social_security_retirement."
        )
    projecting = moved & (year < t)
    if simulation.is_over_dataset and np.any(projecting):
        # Only an input for the scoring year itself counts, so the value read
        # below is that input: neither a value carried from an earlier year's
        # input nor an input for another period does.
        marked = _stored_for(simulation, "projected_year_reweighted", period)
        unmarked = projecting & ~(
            marked
            & np.asarray(
                person.household("projected_year_reweighted", period), dtype=bool
            )
        )
        if np.any(unmarked):
            raise ValueError(
                f"{int(unmarked.sum())} records would be projected or grown "
                "from an earlier Social Security retirement data year on a "
                "dataset "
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
        grown=grown,
    )


@lru_cache(maxsize=None)
def _authored_years(file_path, keys):
    with open(file_path) as file:
        node = yaml.safe_load(file)
    for key in keys:
        node = node[key]
    return frozenset(int(str(instant)[:4]) for instant in node["values"])


def _years_authored(parameter):
    """The years a series' YAML file gives values for. The parameter tree
    also answers for other dates: ``backdate_parameters`` copies a series'
    first value back to 2015, and a series keeps its last value after it."""
    file_path = getattr(parameter, "file_path", None)
    if not file_path:
        raise ValueError(f"{parameter.name} has no source file to read its years from")
    names = parameter.name.split(".")
    stem = Path(file_path).stem
    last = len(names) - 1 - names[::-1].index(stem)
    return _authored_years(str(file_path), tuple(names[last + 1 :]))


def retired_worker_average(parameters, year):
    """The average monthly retired-worker benefit on December 31 of ``year``:
    SSA's where it has published that December, otherwise CBO's projection
    (``RETIRED_WORKER_AVERAGES``), read from the parameter tree, so a reform
    to either series applies. Raises for a December neither gives."""
    for path in RETIRED_WORKER_AVERAGES:
        series = reduce(getattr, path.split("."), parameters)
        if year in _years_authored(series):
            return float(series(f"{year}-01-01"))
    raise ValueError(
        "The average monthly retired-worker benefit is not given for December "
        f"{year} (SSA's actuals from 2022, then CBO's projection through "
        "2036). Records the data-year projection does not cover grow by it "
        "from the December before their data year to the December before "
        "the scoring year, so the scoring year must be 2037 or earlier and "
        "the data year 2023 or later. Or turn off "
        "gov.simulation.project_reported_social_security_retirement."
    )


def grow_from_data_year(person, period):
    """Annual amounts for records grown from their data year by the average
    retired-worker benefit, and zero for every other record.

    A record on the reported route with a data-year amount b_d from a data
    year d <= t that Stage 1 does not project is paid
    b_d x A(t - 1) / A(d - 1), where A(y) is the average monthly
    retired-worker benefit on December 31 of y (``retired_worker_average``).
    A December average includes the COLA effective that December, which is
    first paid in January, so A(t - 1) is the level of year t's payments:
    the same COLA timing as Stage 1's C(E, y). When d = t the record pays
    b_d and reads no average.
    """
    parameters = person.simulation.tax_benefit_system.parameters
    basis = projection_basis(person, period)
    grown = basis["grown"]
    amounts = np.zeros(person.count)
    if not np.any(grown):
        return amounts
    t = period.start.year
    data_year = basis["data_year"]
    amount = basis["amount"]
    later = grown & (data_year < t)
    amounts[grown & (data_year == t)] = amount[grown & (data_year == t)]
    if np.any(later):
        now = retired_worker_average(parameters, t - 1)
        for year in np.unique(data_year[later]):
            rows = later & (data_year == year)
            then = retired_worker_average(parameters, int(year) - 1)
            amounts[rows] = amount[rows] * now / then
    return amounts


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
