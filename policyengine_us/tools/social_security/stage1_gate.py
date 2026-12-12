"""What the data-year projection runs with its switch off.

With ``gov.simulation.project_reported_social_security_retirement`` off, a
run is main's run, and this module holds the only code the projection adds
to it. On every date: the hook's read of whether the switch is on at any
date (``switch_ever_on``), after which the call goes on as made. At some
dates only, for a variable whose formula reads the switch: the hook's read
of the switch at its dates over the calendar years a request covers and,
for a watched name, at the request's start, each on plain copies of the
period (``plain_period``; neither for a period whose first day no date can
hold, and no dates for a period whose last calendar year the scan cannot
bound). And in every case each of those formulas' read of its value
(``projection_on``) and a lookup of whether any data-year input is stored.
Nothing in ``data_year_projection`` runs then, except its check of stored
data-year inputs (``check_switch_off_inputs``), and only where one is
stored. A switch that changes value on a day other than January 1, in a year
a run calculates, is neither off nor on for that year, and the hook refuses
the calculation.
"""

import operator
from datetime import date, timedelta

from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.periods import DAY, ETERNITY, MONTH, YEAR, Instant, Period
from policyengine_core.periods import period as to_period
from policyengine_core.simulations.simulation import _untraced

DATA_YEAR_INPUTS = (
    "social_security_retirement_data_year",
    "social_security_retirement_data_year_reported",
    "social_security_retirement_data_year_age",
)
# The variables that pay or describe the retirement amount, checked against
# the projection's input contract as they are calculated with the switch on.
WATCHED = frozenset(
    {
        "social_security_retirement",
        "social_security_retirement_base",
        "social_security_retirement_projected",
        "social_security_retirement_projected_from_data_year",
        "social_security_retirement_data_year_pia",
    }
)
# Every variable whose formula reads the switch: the watched names and the
# retirement PIA-ratio factor, which reads it to set the factor to one for
# projected records. The hook refuses a switch that changes value off
# January 1 as any of them is calculated.
SWITCH_READERS = WATCHED | {"social_security_retirement_pia_ratio_factor"}


def projection_on(parameters, period):
    """The switch for ``period``, read from ``parameters`` (a formula's
    ``parameters``, or a function of the same kind). A tree without it, such
    as a reduced test tree, has it off. So does a period whose first day no
    date can hold, such as the year 10000: no parameter has a value there and
    main reads none, so the switch is not read and the request is answered as
    on main."""
    try:
        to_period(period).start.date
    except (ValueError, OverflowError):
        return False
    try:
        return bool(
            parameters(
                period
            ).gov.simulation.project_reported_social_security_retirement
        )
    except (AttributeError, ParameterNotFoundError):
        return False


def plain_period(period):
    """``period`` as core reads it (``period()``), rebuilt from plain copies,
    so the hook's arithmetic on it runs none of the caller's own methods: its
    unit as a plain string, its first day as plain whole numbers, and its
    size as a plain whole number or float. A unit that is not a string copies
    as ``"unknown"``, a unit core does not define; a whole float size copies
    as its whole number, as core's own arithmetic counts it; a size that is
    neither a whole number nor a float copies as NaN, which no calendar shape
    has. None where core refuses to read the period, or where its first day
    is not three whole numbers a date can hold: the switch has no value to
    read there."""
    try:
        period = to_period(period)
        if tuple.__len__(period) != 3:
            return None
        unit, start, size = (tuple.__getitem__(period, index) for index in range(3))
        if not isinstance(start, tuple) or tuple.__len__(start) != 3:
            return None
        year, month, day = (
            operator.index(tuple.__getitem__(start, index)) for index in range(3)
        )
        date(year, month, day)
    except Exception:
        return None
    unit = str.__str__(unit) if isinstance(unit, str) else "unknown"
    if isinstance(size, float):
        size = float.__float__(size)
        if size.is_integer():
            size = int(size)
    else:
        try:
            size = operator.index(size)
        except Exception:
            size = float("nan")
    return Period((unit, Instant((year, month, day)), size))


def projection_on_at_start(simulation, period):
    """The switch on the first day of ``period``, read once and untraced: a
    check of the run, not a read by the formula being traced. A period
    without a first day to copy (``plain_period``) has it off, as one whose
    first day no date can hold does in ``projection_on``."""
    period = plain_period(period)
    if period is None:
        return False
    tree = simulation.tax_benefit_system.parameters
    return projection_on(
        lambda request: _untraced(tree(to_period(request).start)), period
    )


def switch_change_after_january_1(simulation, period):
    """The first day other than a January 1 on which the switch changes
    value, in any calendar year ``period`` covers, or None.

    Core answers a month from its calendar year, whose formulas read the
    switch on January 1, so a switch that changes value on another day would
    answer part of a year with the other value. Read with core's own lookup
    on each of the switch's dates and the day before it, so a change on any
    day counts, and neither a date that sets the value already in effect nor
    an entry core never reads (one another entry for the same date shadows)
    does. A tree without the switch, and a period without a first day to
    copy (``plain_period``), such as one whose first day no date can hold,
    have no change. Nor does a period whose last calendar year the scan
    cannot bound (``last_year_scanned``). A period that ends after 9999 is
    scanned through 9999. Only the plain copy's dates are computed.
    """
    period = plain_period(period)
    if period is None:
        return None
    first_year = period.start.year
    last_year = last_year_scanned(period, first_year)
    if last_year is None:
        return None
    try:
        switch = simulation.tax_benefit_system.parameters.gov.simulation
        switch = switch.project_reported_social_security_retirement
    except (AttributeError, ParameterNotFoundError):
        return None
    first = f"{first_year:04d}-01-01"
    last = f"{last_year:04d}-12-31"
    days = sorted(
        {
            entry.instant_str
            for entry in switch.values_list
            if first <= entry.instant_str <= last and entry.instant_str[5:] != "01-01"
        }
    )
    for day in days:
        before = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
        if bool(switch(day)) != bool(switch(before)):
            return day
    return None


def last_year_scanned(period, first_year):
    """The calendar year of ``period``'s last day, through 9999, where
    ``first_year`` is that of its first: ``period`` is a plain copy
    (``plain_period``).

    None for a period of a unit core does not define, or of a size other
    than a whole number from one: such a period reaches no calendar year the
    scan can bound. Core refuses it, or calculates each year it reaches
    through the hook, with a period of its own. Eternity, and a period too
    long to end by 9999, give 9999 without core's last-day arithmetic, which
    counts months one at a time."""
    if period.unit == ETERNITY:
        return 9999
    if period.unit not in (YEAR, MONTH, DAY):
        return None
    try:
        size = operator.index(period.size)
    except TypeError:
        return None
    if size < 1:
        return None
    years_left = 10_000 - first_year
    if size > {YEAR: 1, MONTH: 12, DAY: 366}[period.unit] * years_left:
        return 9999
    try:
        return min(period.stop.year, 9999)
    except OverflowError:
        return 9999


def switch_ever_on(simulation, by=None):
    """Whether any of the switch's dated values is on, or with ``by`` (a day
    as ``YYYY-MM-DD``) any dated on or before it: false for a tree without
    it. Each value is read as set rather than through core's lookup, which
    refuses a date such as 0000-01-01, so a value another entry for the same
    date shadows counts too. Where none dated on or before a day is on, the
    switch is off that day."""
    try:
        switch = simulation.tax_benefit_system.parameters.gov.simulation
        switch = switch.project_reported_social_security_retirement
    except (AttributeError, ParameterNotFoundError):
        return False
    return any(
        bool(entry.value)
        for entry in switch.values_list
        if by is None or entry.instant_str <= by
    )


def stores_data_year_input(simulation):
    """Whether this branch reads an input of any data-year variable, for any
    period."""
    return any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in DATA_YEAR_INPUTS
    )
