"""Project or grow reported retirement benefits from their data year.

Stage 1 of rule-based Social Security projection, switched on by
``gov.simulation.project_reported_social_security_retirement``. For a
covered record, the annual benefit reported in the data year d becomes
an eligibility-cohort primary insurance amount (PIA) equivalent. It follows the
benefit formula, cost-of-living adjustments (COLAs) and claiming factors in
the scoring year t, instead of growing with IRS SOI Social Security benefits
per capita (extended by CBO's total benefits series), as the reported route
does:

    PIA_d  = b_d / (12 * f_d * C(E_d, d))
    AIME_d = the unreformed PIA formula inverted at E_d's bend points
    AIME_t = AIME_d * NAWI(E_t - 2) / NAWI(E_d - 2)
    b_t    = 12 * PIA(AIME_t; E_t, t) * C(E_t, t) * f_t

E = year - age + 62 is the year the record reaches 62, read separately in d
and in t. Stage 1 takes each age in whole years (its floor) when it decides
which records it projects, and refuses a record it projects whose age in t
is not a whole number, so E is a whole year for every record it projects.
b_d is read as twelve full months at the data year's benefit level, so a record whose entitlement began during d, or
whose benefits the earnings test withheld, gets a PIA equivalent below its
PIA; under current law with ages held fixed this nearly cancels in
b_t / b_d, since the dollar rounding of published bend points makes growth
depend slightly on the amount.
C(E, y) multiplies the COLAs effective each December from E through y - 1,
the COLAs in a year-y payment (42 USC 415(i)). f is the claiming factor
(42 USC 402(q), 402(w)). Bend points index to the national average wage
index NAWI(E - 2) (42 USC 415(a)(1)(B)). Earnings through the indexing year
E - 2 index to it too, but later earnings enter average indexed monthly
earnings (AIME) at face value (42 USC 415(b)(3)). Scaling the whole inferred
AIME by the NAWI ratio is therefore the projection's assumption about a
later cohort, not a rule of the statute. Under it, since the PIA formula is
homogeneous of degree one in bend points and AIME (up to the rounding of
published bend points), a record whose age stays fixed between d and t keeps
its place in a later cohort's wage-indexed distribution. A record whose age
advances by t - d keeps its cohort and gets COLAs.

The data year d and the amount b_d come only from two inputs stored under
names distinct from the public retirement amount,
``social_security_retirement_data_year`` and
``social_security_retirement_data_year_reported``. The projection never
infers d from which years hold inputs: a standalone year file would then
give d = t and silently project nothing. The record's age in d is
``social_security_retirement_data_year_age`` where supplied, and its age in
t otherwise, since a projected-year file holds ages fixed. Ages must be
single years: a top-coded 80 or 85 would put every such record in one
cohort. The size of that error depends on the ages behind the top code and
is not measured here.

Input contract. With the switch on, ``check_stage1_contract`` judges input
shape and the policy the projection cannot carry, with the checks it shares
with the projection: the arrays check, made on each array as Stage 1 reads
it, and the projected records' ages and the marker row, judged once the
projection knows which records it projects. Nothing else does. It accepts
the shapes below and refuses any other with one error, ``Stage1InputError``.
It never decodes, unmasks, casts or aliases a value or a period. It runs as
the retirement amount, its base or a Stage 1 output is calculated (the
request, absent and levers rows), and at the start of ``projection_basis``
(every other row).

- Request: a calendar year, or one month from its first day, which core
  answers from its calendar year, in a scoring year from 2001 through 2100.
  In 2000 the projection values the December 1999 COLA at the 2.4 percent
  first paid, where the COLA lever reads the corrected 2.5 percent, and the
  indexing series the projection reads (third-quarter CPI-W and NAWI,
  extended through 2100) end in 2100. The hook checks each year Core
  calculates for ``calculate_divide`` and ``calculate_add``. Core divides a
  calendar year's amount by twelve for a month and can refuse to cache
  a month starting mid-month. Where Core refuses the request itself, as it
  does dividing the retirement amount, a flow, into a month from its
  fifteenth day, its own error stands, not ``Stage1InputError``. Core
  divides a stock, such as ``social_security_retirement_data_year_pia``,
  into that month without refusing. Adding the year from July 2029 through June
  2030 pays calendar 2029. Adding zero or minus one year gives zero
  without calculating any year.
- Loaders: a dataset loaded through ``Microsimulation(dataset=...)`` (a
  single-year file extended by the engine, a ``USMultiYearDataset``, or an
  annual family loaded as one), or a household situation. Both route each
  public amount to its reported source. A marker stored with ``set_input``
  after loading, before the first calculation, counts on the root and on
  branches that keep later inputs. Branches that keep only construction
  inputs, as the marginal-tax-rate branches do, drop it, so a run that
  calculates them carries the marker in its dataset. "On a dataset" below
  means a simulation whose inputs came from one (``holds_dataset_inputs``):
  one that runs over a dataset, or one built from a snapshot, an extracted
  situation or a dump of such a simulation, which is held to the same rows
  as the simulation it copies.
- Keys: every input Stage 1 reads (the three data-year inputs, the marker,
  the four reported amounts and ``age``) is stored for calendar years only.
- Arrays: every array Stage 1 reads is an exact ``numpy.ndarray`` of
  floats, finite and nonnegative. The data year and data-year age are whole
  numbers below 10,000, and so is ``age`` in t for every record the
  projection projects, judged once it knows which (it decides on each age
  in whole years): the levers read a record's cohort from its age as
  stored. A fractional age elsewhere, such as an infant's, is accepted.
- Data-year inputs: each one stored at all is stored for t itself, so core
  never carries one into t. On a dataset, each is stored for every year the
  dataset stores ``age`` for, with the same values in all of them: one past
  report.
- Ages: on a dataset, a record whose data year d is earlier than t, where
  the dataset stores ``age`` for d, has an ``age`` in d equal to its
  data-year age where it supplies one, and to its age in t otherwise.
- Marker: ``projected_year_reweighted`` is 0 or 1 where stored for t. On
  a dataset, a run that projects or grows any record from d < t stores it
  for t, 1 for every household.
- Absent: no period may hold a Stage 1 output as input. This covers the
  projected and grown amounts, the two flags that select them and the
  data-year PIA. Nor may any period hold a public Social Security amount
  left visible after routing (any component or the total), which would pay
  as a final override. The same rule excludes each benefit base and
  source, the retirement worker link and claim age
  (``social_security_retirement_worker_id``,
  ``social_security_retirement_claim_age_months``), ``birth_year`` and the
  calendar-year and date inputs the levers read. It also excludes each
  component's first COLA month, entitlement month and withheld COLAs
  (``social_security_{component}_first_cola_month``, ``_entitlement_month``,
  ``_cola_withheld``). The projection includes every COLA from the cohort's
  eligibility year and has no receipt date. Four factors must come from
  the levers' parameters alone (``social_security_retirement_joint_cola_factor``,
  ``social_security_across_the_board_factor``,
  ``social_security_retirement_payable_factor``,
  ``social_security_payable_factor``). The retirement formula sets the
  PIA-ratio factor to one for a projected or grown record even if a factor
  is stored. This row checks presence alone.
- Levers: the COLA lever's means test, and with it its pre-receipt index,
  is off on every date through the end of t, as the lever itself reads the
  parameter's history (``means_test_ever_enabled``). The test dates COLAs
  from a receipt date, and a projected record has none: an unknown date
  reads as already in payment, while the projection's claiming convention
  dates a fixed-age record below its full retirement age to January of t.
  And wherever the lever is active by the end of t, by its own test of its
  parameters' history (withholding on, a percentage-point change, or an
  alternative rate of zero or more, on any date through then, even where
  its start year leaves every payment unadjusted), the means test's switch
  has a value on every date through then: the lever reads it at each
  payment year, and core raises where it has none. A tree without the
  lever has neither check.

Each record with a data-year amount or age needs a data year. When d <= t,
its age in d cannot exceed its age in t in whole years or fall below it by
more than t - d + 1. In the same year the ages must agree. A covered record
with a positive public amount in t needs a data year even if it has no
data-year amount. Otherwise the switch would silently leave it alone.

A record may store both forms. Where the simulation holds a public input
for d, the public amount there must equal the data-year amount for a record
in both forms. Elsewhere the two amounts need not agree. With the switch
on, a projected or grown record pays from its data-year amount even if it
has a public amount in t. For every other record with a positive data-year
amount, ``social_security_retirement_base`` requires a positive public amount
in t. Both checks read the public amount's value in t, so an amount
aged to zero there, as by a reform that sets the national total to zero
from t, counts as none.

The hook on ``_calculate`` reads the switch on the first day of the
requested period, except for a request in months (one month or several),
for which it reads the switch on January 1 of the year the request starts
in, as Core answers a month from its calendar year. So a change dated
after January 1 applies to calendar years and to requests in months from
the next January 1, because annual formulas read the switch on the first
day of their year, and to a period in years that starts on or after it,
such as the year from July (``year:2029-07``), from that period's start,
where the request row refuses it. With the switch on, the PIA-ratio factor
requests both ``social_security_retirement_projected_from_data_year`` and
``social_security_retirement_grown_from_data_year``. The hook checks both.
With the switch on, the hook refuses a watched request made while a builder
loads a simulation's inputs, as a custom input handler can make one: the
loader has not yet routed public amounts to their sources, and core would
keep the result.

The hook checks the formulas Core runs. A formula called directly, through
``Variable.get_formula``, skips it, but no projected or grown amount
comes out unchecked. With the switch on, each watched formula runs the
projection, which starts with the full check, or reads a watched variable through the
simulation, which the hook checks. A request Core answers from its fast
cache runs no check. One it answers from a variable's stored values, as
it does a request with ``map_to``, runs the checks first. Either way the
result was checked when it was calculated.

t is each year the run calculates the retirement amount for, not only the
year requested.

With the switch off, Core handles the request unchanged. A request whose
first day no date can hold, such as the year 10000, reads the switch as
off. Only where a data-year input is stored does the retirement base run
``check_switch_off_inputs``. It checks those inputs' keys and
arrays and refuses a data-year amount or age without a data year, a record
with a positive data-year amount and no positive public amount for t (one
stored and aged to zero counts as none), which nothing would pay, and any
stored calendar-year input the levers read.

Limits, stated here and handled nowhere:

- values core changes before storing them: it keeps a float input to 32
  bits, so a data year of 2024.00001 is stored, and read, as 2024;
- inputs or parameters changed after the first calculation: a root keeps
  its results, unless the change comes through ``apply_reform`` on that
  simulation (one through a branch that shares its system leaves the root's
  results); a branch drops what it calculated after the checks looked up
  which inputs it holds. With the switch off, the lookup that decides
  whether the switch-off check runs (whether any data-year input is stored)
  records nothing, so data-year inputs stored on a branch after a
  calculation made without any are checked only on a calculation, made after
  them, of a period not already calculated on that branch; once that check
  has run, its own lookups are recorded like the switch-on checks';
- a parameter changed in place, through ``Parameter.update`` on another
  system's root and outside a reform, after a traced simulation on a
  shared tree has read it. A traced simulation reads parameters through
  its own copy of the root, and the update doesn't clear that copy's
  cache. The traced system, and any simulation later built on it, then
  keeps the values from before the update, for every parameter, the
  switch included, while the hook's test of whether the switch is on at
  any date reads the dated values as they now stand. So the formula can
  read the switch as on where the hook found it off at every date and
  checked nothing. Apply such a change as a reform, or build a new
  system;
- row order: on a multi-year dataset core sets each year's arrays by row
  position, so such a dataset keeps one row order in every year;
- a household situation whose inputs are keyed to one year and scored in a
  later one, which the data-year row refuses;
- policyengine.py's loader, which sets public amounts after building the
  simulation, where they stay final overrides, so Stage 1 refuses that
  route until it routes them. With the switch off, the check of stored
  data-year inputs refuses it too wherever the retirement base is
  calculated, since no public amount reaches a reported source; where only
  a stored public amount is read, it pays as on main;
- a COLA lever without a means-test switch that its history test leaves
  inactive through the end of t: the levers row accepts it, and the lever
  raises reading the switch's history for any reported record, as on main;
- a reform that abolishes or neutralizes both amounts and both flags:
  the base then reads no output that runs the full check, and records
  with public amounts keep the reported route.

With the switch on, these paths do not run the projection: a stored
``social_security`` total where no retirement variable is calculated, which
pays as on main; an input stored on a root after the first calculation,
whose earlier results stand; the abolition of both amounts and both flags
and a parameter changed after the first calculation, in the limits above; and a
request whose first day no date can hold, which reads the switch as off. A
request that spans calendar years, with the switch off at its start and on
from a later January 1, is answered as on main: core's error for a period
longer than a year, or a public amount stored for exactly that period as a
final override. Where a reported amount is stored for exactly that period,
main's multi-year rule calculates each calendar year's factors; in a year
the switch is on, the PIA-ratio factor's formula runs the projection's
checks, which refuse the stored multi-year period, but where that factor is
stored or abolished for the year its formula does not run, and the period
pays as on main. ``calculate_add`` answers each calendar year on its own,
projecting or growing records in the years the switch is on.

Coverage and mixing read the scoring year; other benefits are read in t,
and their reported amounts in d too where the simulation holds an input for
d. The Stage 1 outputs describe the projection before the benefit levers
and any abolition, as ``social_security_retirement_reported`` does.

Under current law b_t equals b_d when t equals d. Reforms move b_t through:

- the PIA formula path at (E_t, t), the same path the PIA-ratio lever reads.
  That lever's factor is one for a projected record, so the path applies
  once. Under a formula reform that is not proportional this is an
  approximation: annual receipt does not identify the PIA level the reform
  acts on;
- the full retirement age (FRA) and delayed-credit rate parameters at t, read
  by birth cohort, for the forward claiming factor. A reform that changes the
  FRA of a cohort past its claim date reaches it. The claim months stop at
  the cohort's statutory FRA, so a delayed-credit reform alone moves no
  record: credits apply only where a reform lowers the FRA below the claim
  months. The data-year factor uses the statutory FRA and credit rate,
  because the data-year amount was paid under the law of d;
- COLA, across-the-board and payable-share levers, which
  ``social_security_retirement`` still applies after this projection: the
  COLA lever's rates, not its means test or withheld COLAs, which the
  contract refuses.

Claiming convention. Stage 1 needs a convention, not an imputed claim age.
The statute fixes the factor for a claim month, not the month a later cohort
claims in, so every convention is an assumption. Claim months are the lesser
of 12 times the record's age in d and the statutory FRA of the record's
cohort in each year (E_d in d, E_t in t; ``statutory_claim_months``). A
record whose age advances by t - d keeps its claim age; a fixed-age record
claims at the later cohort's FRA, or at its age in d if younger. Under
current law the claiming factor is 1 in d and in t for every record 67 or
older in d, the highest FRA. From data years 2021 on, those are the only
records at or above their own cohort's FRA in d; from earlier data years, a
record at or above its own cohort's FRA whose 12 times age is below a later
cohort's FRA claims at 12 times its age in d and gets a factor below 1. In
a fixed-age projection the convention is close to holding the claiming
factor at each age. From a 2024 data year the two differ only at ages 65
and 66, whose 1959 and 1958 cohorts have an FRA of 66 and 10 or 8 months,
against 66 and 10 months (1959) or 67 (1960 and later) for the later
cohort. A record whose age advances by other than t - d also moves cohort,
and its factor can change with the cohort's FRA: one aged 64 in 2024 and 66
in 2025 moves from the 1960 cohort to the 1959 cohort and claims 34 months
before its FRA in t, against 36 in d. Holding claim months for every record
is a named sensitivity: in a fixed-age projection a later cohort with a
higher FRA claims further before it and gets a lower factor. Against
holding the factor at each age, it lowers the average projected benefit by
about 2.2 to 2.4 percent by 2029 and 4.5 to 4.6 percent by 2036 (inferred,
not a model run, from Trustees 2024 populations, recipiency rising from 0.2
at 62 to 0.9 at 70 and over, and two assumed claim-age mixes: one gives
mean growth of 1.172 against 1.198 by 2029, 1 - 1.172 / 1.198 = 2.2
percent, and 1.429 against 1.496 by 2036, 4.5 percent; the other 2.4 and
4.6 percent). The convention is a choice to settle before the switch
defaults on.

Stage 1 grows the records it does not project. A record with a reported
retirement source and a positive data-year amount from d <= t grows by the
average retired-worker benefit, unless it has a reported survivor,
dependent or disability amount in d where the simulation holds d. This
includes records mixed only in t and records under 62 or reaching 62
before 1983 by their age in either year.

    b_t = b_d * A(t - 1) / A(d - 1)

A(y) is the average monthly retired-worker benefit on December 31 of y.
Use SSA's actual for each December it publishes, then CBO's February 2026
projection. Year t pays at the December before it, since a COLA effective
in December first pays in January. The calculation raises if neither
series gives a December the record needs, or if a reform sets one to zero
or less. When d = t the record pays b_d and reads no average.

Grown records keep the COLA, across-the-board and payable-share levers.
The PIA-ratio lever infers from the public amount, which a record stored
only in data-year form lacks. Its factor is one for every grown record so
the payment is the same in either form.

A record mixed in d stays on the reported route. So does one without a
data-year amount or with d > t. The other components keep the per-capita
growth that dataset extension applies to reported amounts. A calculated
retirement source in t pays the calculator's amount.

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
with a survivor, dependent or disability amount in d is mixed only where the
simulation holds d, so a year file for t that drops that amount would
project or grow it alone but not in its family. Year files store it with
its data year and no data-year amount, which keeps it on the reported route
in both.
"""

from datetime import date
from fractions import Fraction
from functools import reduce

import numpy as np
import yaml
from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.periods import MONTH, YEAR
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
from policyengine_us.tools.social_security.stage1_gate import DATA_YEAR_INPUTS
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.tools.social_security_benefit_levers import (
    SocialSecurityBenefitSource,
    means_test_ever_enabled,
)

PREFIX = "social_security_retirement"
FIRST_ELIGIBILITY_YEAR = 1983
EARLIEST_CLAIM_MONTHS = 744
LATEST_CLAIM_MONTHS = 840
FACTORS = (0.9, 0.32, 0.15)
SWITCH = "gov.simulation.project_reported_social_security_retirement"
# The scoring years the switch accepts. 2001 is the first whose December
# valuation reads the corrected December 1999 COLA (2.5 percent), the rate
# the COLA lever reads; in 2000 the projection reads the 2.4 percent first
# paid. The indexing series the projection reads (third-quarter CPI-W and
# NAWI, extended in uprating_extensions) end in 2100.
FIRST_SCORING_YEAR = 2001
LAST_SCORING_YEAR = 2100

DATA_YEAR = f"{PREFIX}_data_year"
DATA_YEAR_AMOUNT = f"{PREFIX}_data_year_reported"
DATA_YEAR_AGE = f"{PREFIX}_data_year_age"
MARKER = "projected_year_reweighted"
COMPONENTS = ("retirement", "survivors", "dependents", "disability")
REPORTED = tuple(f"social_security_{name}_reported" for name in COMPONENTS)
PROJECTION_OUTPUTS = (
    f"{PREFIX}_projected",
    f"{PREFIX}_projected_from_data_year",
    f"{PREFIX}_data_year_pia",
    f"{PREFIX}_grown",
    f"{PREFIX}_grown_from_data_year",
)
# Both series give December 2025. SSA's actual takes precedence.
RETIRED_WORKER_AVERAGES = (
    "calibration.gov.ssa.social_security.average_monthly_benefit.retired_workers",
    "calibration.gov.cbo.oasdi.oasi.average_monthly_benefit.retired_workers",
)
# Calendar-year inputs the Social Security levers read: input-only years, and
# the household calculator's dates.
CALENDAR_YEAR_INPUTS = tuple(
    f"social_security_{component}_{field}"
    for component in COMPONENTS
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
CALENDAR_INPUTS = ("birth_year", *CALENDAR_YEAR_INPUTS, *CALENDAR_DATE_INPUTS)
# Other inputs the COLA lever reads for each component: the first COLA month
# and entitlement month, and the COLAs withheld by hand. Stage 1 includes
# every COLA from the projected cohort's eligibility year and has no receipt
# date, so it reads none of them.
LEVER_INPUTS = tuple(
    f"social_security_{component}_{field}"
    for component in COMPONENTS
    for field in ("first_cola_month", "entitlement_month", "cola_withheld")
)
# Factors the retirement amount multiplies the projection by, which their
# formulas set from the levers' parameters. A stored one would replace the
# lever. The PIA-ratio factor is not among them: the retirement formula sets
# it to one for a projected or grown record, whatever is stored.
LEVER_FACTORS = (
    f"{PREFIX}_joint_cola_factor",
    "social_security_across_the_board_factor",
    f"{PREFIX}_payable_factor",
    "social_security_payable_factor",
)
# Inputs that must be absent with the switch on. A loader moves each public
# amount to its reported source; one left visible pays as a final override.
ABSENT = (
    *PROJECTION_OUTPUTS,
    "social_security",
    *(f"social_security_{name}" for name in COMPONENTS),
    *(f"social_security_{name}_base" for name in COMPONENTS),
    *(f"social_security_{name}_source" for name in COMPONENTS),
    f"{PREFIX}_worker_id",
    f"{PREFIX}_claim_age_months",
    *CALENDAR_INPUTS,
    *LEVER_INPUTS,
    *LEVER_FACTORS,
)
# Inputs Stage 1 reads, each stored for calendar years only.
READ_INPUTS = (*DATA_YEAR_INPUTS, MARKER, *REPORTED, "age")


class Stage1InputError(ValueError):
    """An input shape the data-year projection's contract does not accept."""


def _refuse(accepted, differs, *, switch_on=True, policy=False):
    remedy = "turn the switch off" if switch_on else "remove the data-year inputs"
    shape = "Set the policy that way" if policy else "Store the inputs in that shape"
    raise Stage1InputError(
        f"With {SWITCH} {'on' if switch_on else 'off'}, Stage 1 accepts "
        f"{accepted}; {differs}. {shape}, or {remedy}."
    )


def _record_presence_read(simulation, name):
    """Count a lookup of which periods hold an input of ``name`` as a read.

    The lookup reads no value, so core records nothing, and a branch that
    later stores ``name`` would keep a result calculated without it.
    Recorded as derived from other periods (core's
    ``StoreHistory.record_derived`` keeps the earliest number), an input
    stored on a branch for any period of ``name`` drops every value numbered
    from here on.
    """
    simulation._get_store_history().record_derived(name, next_sequence_number())


def _calendar_year(key):
    """Whether ``key`` is a calendar year (twelve months from January
    included, which core stores under the calendar year's key)."""
    key = to_period(key)
    return key.unit == YEAR and key == key.this_year


def _input_periods(simulation, name):
    """The periods of ``name`` this branch reads an input for, as a read."""
    _record_presence_read(simulation, name)
    holder = simulation.get_holder(name)
    return holder.get_input_periods(simulation.branch_name)


def _input_years(simulation, name):
    """The calendar years this branch reads an input of ``name`` for, as
    plain whole numbers."""
    return {
        int(known.start.year)
        for known in _input_periods(simulation, name)
        if _calendar_year(known)
    }


def _read(simulation, name, period, *, whole=False, switch_on=True):
    """``name`` for ``period`` as Stage 1 reads it (the arrays row): an exact
    ``numpy.ndarray`` of floats, finite and nonnegative, and with ``whole``
    whole numbers below 10,000."""
    values = simulation.get_variable_population(name)(name, period)
    if type(values) is not np.ndarray:
        problem = f"a {type(values).__name__}"
    elif not np.issubdtype(values.dtype, np.floating):
        problem = f"{values.dtype} values"
    else:
        bad = ~np.isfinite(values) | (values < 0)
        if whole:
            bad |= (values != np.floor(values)) | (values >= 10_000)
        problem = f"{int(bad.sum())} invalid values" if np.any(bad) else None
    if problem is not None:
        _refuse(
            "exact numpy float arrays, finite and nonnegative, with whole "
            "numbers below 10,000 for the data year and data-year age",
            f"{name} for {to_period(period)} holds {problem}",
            switch_on=switch_on,
        )
    return values


def _check_request(period):
    """The request row: a calendar year or one month from its first day, in
    a scoring year from 2001 through 2100."""
    period = to_period(period)
    one_month = period.unit == MONTH and period.size == 1 and period.start.day == 1
    if not (_calendar_year(period) or one_month):
        _refuse(
            "a request for a calendar year or one month from its first day",
            f"the request is for {period}",
        )
    if not FIRST_SCORING_YEAR <= period.start.year <= LAST_SCORING_YEAR:
        _refuse(
            f"a scoring year from {FIRST_SCORING_YEAR} through "
            f"{LAST_SCORING_YEAR}: in 2000 it values the December 1999 COLA at "
            "the 2.4 percent first paid, where the COLA lever reads the "
            "corrected 2.5 percent, and the indexing series it reads end in "
            f"{LAST_SCORING_YEAR}",
            f"the request is for {period.start.year}",
        )


def _check_absent(simulation, names, *, switch_on=True):
    """The absent row: no input stored for any period of ``names``. Presence
    only; no value is read. With the switch off it is called for the
    calendar inputs alone, and names only those."""
    stored = [name for name in names if _input_periods(simulation, name)]
    if stored:
        _refuse(
            (
                "no stored input of a Stage 1 output, a public Social Security "
                "amount left visible after loading, a benefit base or source, a "
                "worker link, a claim age, birth_year, a calendar-year or date "
                "input the Social Security levers read, a first COLA month, an "
                "entitlement month, a withheld COLA, or a lever factor the "
                "retirement amount reads"
            )
            if switch_on
            else (
                "no stored birth_year, or calendar-year or date input the "
                "Social Security levers read, beside data-year inputs"
            ),
            f"this simulation stores {', '.join(stored)}",
            switch_on=switch_on,
        )


def _check_keys(simulation, names, *, switch_on=True):
    """The keys row: every input of ``names`` stored for a calendar year."""
    for name in names:
        other = sorted(
            str(known)
            for known in _input_periods(simulation, name)
            if not _calendar_year(known)
        )
        if other:
            _refuse(
                "inputs it reads stored for calendar years only",
                f"{name} is stored for {', '.join(other)}",
                switch_on=switch_on,
            )


def _check_data_year_inputs(simulation, period):
    """The data-year row; returns the three inputs for t."""
    t = period.start.year
    over_dataset = holds_dataset_inputs(simulation)
    age_years = _input_years(simulation, "age") if over_dataset else set()
    inputs = {}
    for name in DATA_YEAR_INPUTS:
        whole = name != DATA_YEAR_AMOUNT
        inputs[name] = now = _read(simulation, name, period, whole=whole)
        years = _input_years(simulation, name)
        if not years:
            continue
        if t not in years:
            _refuse(
                "each data-year input stored for the scoring year itself",
                f"{name} is stored for {sorted(years)}, not {t}",
            )
        if age_years - years:
            _refuse(
                "on a dataset, each data-year input stored for every year the "
                "dataset stores age for",
                f"{name} is not stored for {sorted(age_years - years)}",
            )
        for year in sorted(age_years - {t}):
            then = _read(simulation, name, to_period(year), whole=whole)
            differs = then != now
            if np.any(differs):
                _refuse(
                    "on a dataset, one past report: each record's data-year "
                    "inputs the same in every year",
                    f"{int(differs.sum())} records hold a {name} for {year} "
                    f"other than the one for {t}",
                )
    return inputs


def _check_ages(simulation, period, year, supplied_age):
    """The ages row: on a dataset, ``age`` in a held earlier data year equals
    the data-year age, or the age in t where none is supplied."""
    if not holds_dataset_inputs(simulation):
        return
    t = period.start.year
    expected = np.where(
        supplied_age > 0, supplied_age, _read(simulation, "age", period)
    )
    held = _input_years(simulation, "age")
    for d in np.unique(year[(year > 0) & (year < t)]):
        d = int(d)
        if d not in held:
            continue
        differs = (year == d) & (_read(simulation, "age", to_period(d)) != expected)
        if np.any(differs):
            _refuse(
                "on a dataset, ages in a held data year equal to the "
                "data-year age, or to the age in the scoring year where none "
                "is supplied",
                f"{int(differs.sum())} records' age for {d} differs",
            )


def _cola_lever_active(policy, t):
    """Whether the COLA lever is active through the end of t by
    ``reported_joint_cola_factor``'s test of its parameters' history:
    withholding on, a percentage-point change, or an alternative rate of
    zero or more, on any date through December 31 of t, whether or not its
    start year lets it adjust a payment by then. Only then does the lever
    read its means-test switch at a payment year. Read here as the lever
    reads it, since the lever's reading is inline."""
    end = f"{t}-12-31"
    for name in ("withholding_enabled", "pp_change", "alternative_rate"):
        try:
            entries = getattr(policy, name).values_list
        except (AttributeError, ParameterNotFoundError):
            continue
        for entry in entries:
            if entry.instant_str > end or entry.value is None:
                continue
            if entry.value >= 0 if name == "alternative_rate" else bool(entry.value):
                return True
    return False


def _check_levers(simulation, period):
    """The levers row: the COLA lever's means test, and with it its
    pre-receipt index, not enabled on any date through the end of t, by the
    lever's own reading of its parameter's history. And wherever the lever
    is active by then, by its own test of its parameters' history, its
    means-test switch has a value on every date through the end of t: the
    lever reads it at each payment year, and core raises where it has none.
    A tree without the lever has neither check."""
    t = to_period(period).start.year
    try:
        policy = simulation.tax_benefit_system.parameters.gov.contrib.ssa
        policy = policy.benefit_levers.cola
    except (AttributeError, ParameterNotFoundError):
        return
    try:
        entries = policy.means_test.enabled.values_list
    except (AttributeError, ParameterNotFoundError):
        entries = None
    if entries is not None and means_test_ever_enabled(policy, t):
        _refuse(
            "the COLA lever's means test off on every date through the end of "
            "the scoring year: the test reads a receipt date, which a "
            "projected record does not have",
            f"it is enabled on or before December 31, {t}",
            policy=True,
        )
    end = f"{t}-12-31"
    if entries is None:
        undefined = "its means-test switch is missing"
    else:
        gaps = [
            e.instant_str for e in entries if e.instant_str <= end and e.value is None
        ]
        undefined = gaps and f"its means-test switch has no value from {min(gaps)}"
    if undefined and _cola_lever_active(policy, t):
        _refuse(
            "a value for the COLA lever's means-test switch on every date "
            "through the end of the scoring year wherever the lever adjusts a "
            "COLA by then: the lever reads it at each payment year",
            f"the lever adjusts a COLA by December 31, {t}, and {undefined}",
            policy=True,
        )


def check_stage1_contract(simulation, period, *, arrays):
    """Judge the simulation's inputs against Stage 1's input contract (the
    module docstring) and raise ``Stage1InputError`` for anything else.

    With ``arrays`` false, as each watched variable is calculated, only the
    request, absent and levers rows. With it true, every row the projection's
    arrays need, returning the three data-year inputs for the scoring year.
    """
    _check_request(period)
    _check_absent(simulation, ABSENT)
    _check_levers(simulation, period)
    if not arrays:
        return None
    period = to_period(period)
    _check_keys(simulation, READ_INPUTS)
    inputs = _check_data_year_inputs(simulation, period)
    _check_ages(simulation, period, inputs[DATA_YEAR], inputs[DATA_YEAR_AGE])
    return inputs


def _check_marker(simulation, period, projecting):
    """The marker row: 0 or 1 where stored for t, and on a dataset that
    projects or grows a record from an earlier data year, stored for t and 1
    for every household."""
    t = period.start.year
    stored = t in _input_years(simulation, MARKER)
    marker = _read(simulation, MARKER, period) if stored else None
    if stored and np.any((marker != 0) & (marker != 1)):
        _refuse(
            f"{MARKER} 0 or 1",
            f"it holds other values for {t}",
        )
    if (
        holds_dataset_inputs(simulation)
        and np.any(projecting)
        and not (stored and np.all(marker == 1))
    ):
        _refuse(
            "on a dataset that projects or grows a record from an earlier data year, "
            f"{MARKER} stored for the scoring year and 1 for every household",
            f"{int(np.sum(projecting))} records would be projected or grown into {t}, "
            "which the dataset does not mark reweighted for every household",
        )


def _untagged(year, amount, supplied_age, *, switch_on=True):
    untagged = ((amount > 0) | (supplied_age > 0)) & (year == 0)
    if np.any(untagged):
        _refuse(
            f"a data-year amount or age only beside {DATA_YEAR}",
            f"{int(untagged.sum())} records store one without it",
            switch_on=switch_on,
        )


def check_switch_off_inputs(person, period):
    """With the switch off and a data-year input stored: the keys and arrays
    rows on the data-year inputs, then no data-year amount or age without a
    data year, no record with a positive data-year amount and no positive
    public amount for the period (nothing would pay it), and none of the
    calendar-year inputs the levers read."""
    simulation = person.simulation
    _check_absent(simulation, CALENDAR_INPUTS, switch_on=False)
    _check_keys(simulation, DATA_YEAR_INPUTS, switch_on=False)
    year, amount, supplied_age = (
        _read(simulation, name, period, whole=name != DATA_YEAR_AMOUNT, switch_on=False)
        for name in DATA_YEAR_INPUTS
    )
    _untagged(year, amount, supplied_age, switch_on=False)
    public = np.asarray(person(f"{PREFIX}_reported", period)) > 0
    unpaid = (amount > 0) & ~public
    if np.any(unpaid):
        _refuse(
            f"a positive public amount for {period} beside each positive "
            "data-year amount",
            f"{int(unpaid.sum())} records have a data-year amount and no "
            f"positive public amount for {period}, which only the projection pays",
            switch_on=False,
        )


def check_data_year_only_projected(person, period, projected):
    """A positive data-year amount that Stage 1 neither projects nor grows
    needs a positive public amount in t to pay instead."""
    simulation = person.simulation
    amount = _read(simulation, DATA_YEAR_AMOUNT, period)
    public = _read(simulation, f"{PREFIX}_reported", period) > 0
    unpaid = (amount > 0) & ~public & ~np.asarray(projected, dtype=bool)
    if np.any(unpaid):
        _refuse(
            f"a positive public amount for {period} beside each positive "
            "data-year amount the projection does not pay",
            f"{int(unpaid.sum())} records have no positive "
            f"public amount for {period} to pay instead",
        )


def _data_year_age(person, period, supplied_age):
    """Each record's age in t and in its data year: the supplied data-year
    age where above zero, and the age in t otherwise, since a
    projected-year file holds ages fixed. Ages in d are never read from
    ``age`` inputs for d: in a household situation, a person without one
    would read the default age that another person's input there fills in.
    """
    age_now = np.floor(_read(person.simulation, "age", period)).astype(int)
    return age_now, np.where(supplied_age > 0, supplied_age, age_now)


def _sibling_benefits(simulation, person, period, year, tagged):
    """Sibling benefits in t and in d. In t a calculated source counts too.
    In d count a reported amount only where the simulation holds that year.
    """
    t = period.start.year
    mixed_now = np.zeros(person.count, dtype=bool)
    mixed_then = np.zeros(person.count, dtype=bool)
    earlier = np.unique(year[tagged & (year < t)])
    for other in COMPONENTS[1:]:
        reported = f"social_security_{other}_reported"
        now = _read(simulation, reported, period) > 0
        source = person(f"social_security_{other}_source", period)
        mixed_now |= now | (source != SocialSecurityBenefitSource.reported)
        held = _input_years(simulation, reported)
        if t in held:
            mixed_then |= (year == t) & now
        for d in earlier:
            if int(d) in held:
                then = _read(simulation, reported, to_period(int(d)))
                mixed_then |= (year == d) & (then > 0)
    return mixed_now, mixed_then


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


def projection_basis(person, period):
    """Which records Stage 1 projects or grows, and their inputs, after
    ``check_stage1_contract`` and the per-record rules in the module
    docstring."""
    simulation = person.simulation
    period = to_period(period)
    inputs = check_stage1_contract(simulation, period, arrays=True)
    t = period.start.year
    year = inputs[DATA_YEAR].astype(int)
    amount = inputs[DATA_YEAR_AMOUNT]
    supplied_age = inputs[DATA_YEAR_AGE].astype(int)
    _untagged(year, amount, supplied_age)
    tagged = year > 0
    stored = tagged & (amount > 0)
    age_now, age_then = _data_year_age(person, period, supplied_age)
    # One year of slack for a birthday between the two reference dates,
    # except in the data year itself.
    lowest = age_now - (t - year) - (year < t)
    impossible = tagged & (year <= t) & ((age_then > age_now) | (age_then < lowest))
    if np.any(impossible):
        _refuse(
            f"a data-year age no higher than the age in {t} and no more than "
            "one year below it minus the years since the data year (equal to "
            "it in the data year)",
            f"{int(impossible.sum())} records give another",
        )
    public_amount = _read(simulation, f"{PREFIX}_reported", period)
    public = public_amount > 0
    eligibility_now = t - age_now + 62
    reported_source = (
        person(f"{PREFIX}_source", period) == SocialSecurityBenefitSource.reported
    )
    mixed_now, mixed_then = _sibling_benefits(simulation, person, period, year, tagged)
    covered = (
        reported_source
        & (age_now >= 62)
        & (eligibility_now >= FIRST_ELIGIBILITY_YEAR)
        & ~mixed_now
        & ~mixed_then
    )
    missing = covered & public & ~tagged
    if np.any(missing):
        _refuse(
            f"a covered record's public amount beside its {DATA_YEAR}",
            f"{int(missing.sum())} records have a public amount and no data "
            "year; for a record mixed in its data year, store the data year "
            "alone",
        )
    held = _input_years(simulation, f"{PREFIX}_reported") if np.any(stored) else ()
    for d in np.unique(year[stored]):
        if int(d) not in held:
            continue
        then = _read(simulation, f"{PREFIX}_reported", to_period(int(d)))
        # A record in both forms: a public amount for t or for d.
        differs = stored & (year == d) & (public | (then > 0)) & (then != amount)
        if np.any(differs):
            _refuse(
                "a record in both forms whose public amount in its data year "
                "equals its data-year amount",
                f"{int(differs.sum())} records' public amount for {int(d)} differs",
            )
    eligibility_then = year - age_then + 62
    modeled = (
        stored
        & (year <= t)
        & covered
        & (age_then >= 62)
        & (eligibility_then >= FIRST_ELIGIBILITY_YEAR)
    )
    # A year file for t cannot see a sibling amount in d. It leaves out
    # b_d for such a record, so a dataset that holds d must leave it alone too.
    grown = stored & (year <= t) & reported_source & ~modeled & ~mixed_then
    # The levers read a record's cohort from its age as stored, so a record
    # the projection projects has a whole-number age in t.
    age = _read(simulation, "age", period)
    fractional = modeled & (age != np.floor(age))
    if np.any(fractional):
        _refuse(
            f"a whole-number age in {t} for every record it projects",
            f"{int(fractional.sum())} records it would project hold another",
        )
    _check_marker(simulation, period, (modeled | grown) & (year < t))
    return dict(
        modeled=modeled,
        grown=grown,
        data_year=year,
        amount=amount,
        age_then=age_then,
        age_now=age_now,
        eligibility_then=eligibility_then,
        eligibility_now=eligibility_now,
    )


def _authored_years(series):
    """Read the years from the source. The tree backdates the first value
    to 2015 and carries the last one forward. Both files put retired_workers
    directly under average_monthly_benefit.
    """
    path = getattr(series, "file_path", None)
    if not path:
        raise ValueError(f"{series.name} has no source file for its published years")
    with open(path) as source:
        values = yaml.safe_load(source)["retired_workers"]["values"]
    return {int(str(key)[:4]) for key in values}


def _retired_worker_averages(parameters, years):
    """December averages for the years needed, at the policy in force.

    A reform may change an average but must leave it finite and positive.
    """
    averages = {}
    for path in RETIRED_WORKER_AVERAGES:
        series = reduce(getattr, path.split("."), parameters)
        for year in years & _authored_years(series):
            average = float(series(f"{year}-01-01"))
            if not np.isfinite(average) or average <= 0:
                raise ValueError(
                    f"{path} gives {average} for December {year}. Growth "
                    "needs a finite, positive average."
                )
            averages[year] = average
        years = years.difference(averages)
        if not years:
            return averages
    raise ValueError(
        "Neither SSA nor CBO gives an average monthly retired-worker benefit "
        f"for December {min(years)}. Growth needs both the December before "
        "the data year and the December before the scoring year."
    )


def grow_from_data_year(person, period, parameters):
    """Grow each uncovered retirement amount from its own data year."""
    basis = projection_basis(person, period)
    grown = basis["grown"]
    amounts = np.zeros(person.count)
    amounts[grown] = basis["amount"][grown]
    t = int(period.start.year)
    year = basis["data_year"]
    earlier = np.unique(year[grown & (year < t)])
    if earlier.size:
        years = {int(d) - 1 for d in earlier} | {t - 1}
        average = _retired_worker_averages(parameters, years)
        for d in earlier:
            amounts[grown & (year == d)] *= average[t - 1] / average[int(d) - 1]
    return amounts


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
    # The PIA functions take a plain int year only.
    t = int(period.start.year)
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
        months_then = statutory_claim_months(e_then[k], basis["age_then"][i])
        months_now = statutory_claim_months(e_now[k], basis["age_then"][i])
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
