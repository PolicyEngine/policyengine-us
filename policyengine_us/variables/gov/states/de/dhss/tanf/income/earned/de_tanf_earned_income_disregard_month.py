from policyengine_core import periods
from policyengine_core.periods import instant
from policyengine_core.variables.boolean_input import read_boolean_input

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_unit_is_unsettled import (
    is_unsettled,
)

# The lists of TANF earnings and the age limits have no values before this month.
FIRST_COUNTED_MONTH = instant("2010-07-01")
CYCLE = "de_tanf_earned_income_disregard_month"


def _entry_masks(population, name, period):
    """Recover entries before Core fills missing rows and repeats annual values."""
    simulation = population.simulation
    source = (
        getattr(simulation, "_ltss_builder_input", None)
        or getattr(simulation, "situation_input", None)
        or {}
    )
    rows = source.get(population.entity.plural, {}).values()
    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_calculation_period
    )
    covered, starting, affirmative = [], [], []
    units, sizes = [], []
    month_at_setup = False
    for row in rows or [source]:
        values = row.get(name)
        if not isinstance(values, dict):
            values = {str(default): values}
        # Core reads 2026-01, month:2026-01 and month:2026-01:1 as one month.
        entered = {
            periods.period(key if isinstance(key, int) else str(key)): value
            for key, value in values.items()
            if value is not None
        }
        matching = [
            p
            for p in entered
            if p.unit in (MONTH, YEAR) and p.start <= period.start <= p.stop
        ]
        covered.append(bool(matching))
        starting.append(any(p.start == period.start for p in matching))
        if name == "is_tanf_enrolled":
            # A narrower correction takes precedence over a longer entry.
            record = min(matching, key=lambda p: p.size_in_months, default=None)
            affirmative.append(entered.get(record, False))
            units.append(record.unit if record else "")
            sizes.append(record.size_in_months if record else 0)
            # Core expands years into months but stores multi-month periods whole.
            month_at_setup |= any(p == period or p.unit == YEAR for p in matching)
    # Axes repeat the original block of households in input order.
    return (
        np.resize(covered, population.count),
        np.resize(starting, population.count),
        bool(rows) or name in source,
        np.resize(read_boolean_input(name, affirmative), population.count)
        if affirmative
        else None,
        np.resize(units, population.count) if units else None,
        np.resize(sizes, population.count) if sizes else None,
        month_at_setup,
    )


def received_tanf(spm_unit, period):
    enrolled = spm_unit("is_tanf_enrolled", period)
    reported = spm_unit("receives_tanf", period)
    covered, _, _, affirmative, units, sizes, month_at_setup = _entry_masks(
        spm_unit, "is_tanf_enrolled", period
    )
    simulation = spm_unit.simulation
    inputs = simulation.get_holder("is_tanf_enrolled").get_input_periods(
        simulation.branch_name
    )
    value = affirmative
    if period in inputs:
        if not month_at_setup:
            value = enrolled
        elif np.any(covered):
            # A shorter entry for a different family can pad this row with false.
            shorter = sizes > np.min(sizes[covered])
            padded = affirmative & ~enrolled & shorter
            multi_month = (units == MONTH) & (sizes > 1)
            value = where(multi_month | padded, affirmative, enrolled)
    return where(covered, value, enrolled | reported)


def _record(person, month, entered):
    _, starting, has_entries, *_ = _entry_masks(person, CYCLE, month)
    # Core stores a multi-month input under its full period. Read it there
    # without asking the monthly formula to calculate that entire period.
    value = np.zeros(person.count, dtype=int)
    for entry in sorted(entered, key=lambda p: p.size, reverse=True):
        if entry.unit == MONTH and entry.first_month == month:
            record = person(CYCLE, entry)
            value = where(record > 0, record, value)
    if not has_entries:
        return value
    # An entry for a longer period counts once, in its first month.
    return where(starting, value, 0)


def advance_entered_month(person, month, value, parameters):
    """The month of the cycle that follows ``value`` in ``month``."""
    following = month.offset(1, MONTH)
    # Before the first modeled grant, keep advancing the entered month
    # without looking up earnings before the child age limits begin.
    if following.start < (2011, 10, 1):
        return where(value > 0, value + 1, 0)
    # DSSM 4004.2: "When an earner's wages are so low ($90 or less in the
    # month)", that month does not count as one of the four, and the earner
    # is eligible for four additional months.
    p = parameters(month).gov.states.de.dhss.tanf.income.deductions
    earnings = person("de_tanf_gross_earned_income", month)
    # Without an entry, zero can also mean that nobody knows the wages. So only an
    # entered zero shows a month without work.
    name = "tanf_gross_earned_income"
    no_work = _entry_masks(person, name, month)[0] & (person(name, month) == 0)
    # Round the gap, because amounts are stored in single precision.
    low_earnings = ((earnings > 0) | no_work) & (
        np.round(earnings - p.work_expense, 3) <= 0
    )
    first_phase = value <= p.earned_income_disregard.percentage_months
    # DSSM 4004.4: a month in which the disregards are denied counts.
    denied = person("de_tanf_earned_income_disregard_denied", month)
    # When a place in the unit is open, the new months could raise the grant
    # above the manual's amount.
    unsettled = is_unsettled(person, following, parameters)
    counted = where(low_earnings & first_phase & ~denied & ~unsettled, 0, value)
    return where(value > 0, counted + 1, 0)


class de_tanf_earned_income_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Month of the Delaware TANF earned income disregard cycle"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5"
    documentation = (
        "Months 1 to 4 allow the flat and percentage disregards. Months "
        "5 to 12 allow only the flat disregard. Month 13 means exhausted. "
        "Uses recorded monthly TANF receipt since July 2010, wages and "
        "suspensions. A positive entry sets this earner's cycle month "
        "only for the first month supplied. Calendar-year entries apply in January only. "
        "Without original inputs, stored values are used. With receipt history, later "
        "events advance the cycle across years. Without history an entry "
        "advances through December. Supply monthly wages for uneven pay. "
        "Without a record or receipt history, zero allows both disregards. "
        "A month with earnings of $90 or less doesn't count as one of the "
        "first 4 months, and the 4 months start again. After a month supplied "
        "directly, that needs entries that settle who is in the assistance "
        "unit (see de_tanf_unit_is_unsettled). For a month without work, enter "
        "0 in tanf_gross_earned_income. A blank doesn't start them again there, "
        "because it doesn't show that there was no work. A month in which the "
        "disregards are denied counts as one of the first 4."
    )

    def formula(person, period, parameters):
        return effective_month(person, period, parameters)


def effective_month(person, period, parameters):
    """Include this earner's record even when an input bypasses the formula."""
    simulation = person.simulation
    entered = simulation.get_holder(CYCLE).get_input_periods(simulation.branch_name)
    recorded_months = {
        m.first_month
        for m in entered
        if m.unit == MONTH and FIRST_COUNTED_MONTH <= m.start <= period.start
    }
    explicit = np.zeros(person.count, dtype=int)
    current = (
        _record(person, period, entered) if period in recorded_months else explicit
    )
    # Each entry replaces the count, which then goes on month by month.
    month = min(
        (m for m in recorded_months if m.start.year == period.start.year),
        default=period,
    )
    while month.start <= period.start:
        if month in recorded_months:
            value = _record(person, month, entered)
            explicit = where(value > 0, value, explicit)
        if month.start < period.start:
            explicit = advance_entered_month(person, month, explicit, parameters)
        month = month.offset(1, MONTH)

    receipt_months = {
        month
        for name in ("is_tanf_enrolled", "receives_tanf")
        for entry in simulation.get_holder(name).get_input_periods(
            simulation.branch_name
        )
        if entry.unit == MONTH
        for month in entry.get_subperiods(MONTH)
        if FIRST_COUNTED_MONTH <= month.start < period.start
    }
    if receipt_months:
        spm_unit = person.spm_unit.reference_entity
        months_used = np.zeros(person.count, dtype=int)

        disregard = parameters(
            period
        ).gov.states.de.dhss.tanf.income.deductions.earned_income_disregard

        suspension_months = set(
            simulation.get_holder(
                "de_tanf_earned_income_disregard_suspended"
            ).get_input_periods(simulation.branch_name)
        )
        has_receipt = np.zeros(person.count, dtype=bool)
        no_receipt_months = np.zeros_like(months_used)
        last_wages_above_allowance = np.zeros(person.count, dtype=bool)
        last_suspended = np.zeros(person.count, dtype=bool)
        month = min(receipt_months | recorded_months)
        while month.start < period.start:
            received = (
                spm_unit.project(received_tanf(spm_unit, month))
                if month in receipt_months
                else np.zeros(person.count, dtype=bool)
            )
            has_receipt |= received
            suspended = (
                person.spm_unit("de_tanf_earned_income_disregard_suspended", month)
                if month in suspension_months
                else np.zeros_like(received)
            )
            if month in receipt_months:
                work_expense = parameters(
                    month
                ).gov.states.de.dhss.tanf.income.deductions.work_expense
                wages = person("de_tanf_gross_earned_income", month)
                wages_above_allowance = wages > work_expense
                denied = person("de_tanf_earned_income_disregard_denied", month)
                qualifies = received & (
                    wages_above_allowance | (denied & last_wages_above_allowance)
                )
                last_wages_above_allowance = received & wages_above_allowance
            else:
                qualifies = received
                last_wages_above_allowance = received

            # The flat-only phase advances with calendar time, including gaps.
            # Before it, a suspension of one month pauses the count. A second
            # month in a row ends it.
            pauses = suspended & ~last_suspended
            last_suspended = suspended
            exhausted = months_used >= disregard.flat_months
            months_used = where(
                months_used >= disregard.percentage_months,
                min_(months_used + 1, disregard.flat_months),
                where(
                    pauses,
                    months_used,
                    where(qualifies & ~suspended, months_used + 1, 0),
                ),
            )
            no_receipt_months = where(received & ~suspended, 0, no_receipt_months + 1)
            months_used = where(no_receipt_months >= 12, 0, months_used)
            if month in recorded_months:
                # An entry cannot renew exhausted deductions before 12 months off.
                recorded = _record(person, month, entered)
                use_record = (recorded > 0) & ~exhausted
                # Low earnings in that month start the first four months again.
                used = advance_entered_month(person, month, recorded, parameters) - 1
                months_used = where(
                    use_record, min_(used, disregard.flat_months), months_used
                )
                no_receipt_months = where(use_record, 0, no_receipt_months)
            month = month.offset(1, MONTH)

        use_current = (current > 0) & (months_used < disregard.flat_months)
        return where(
            has_receipt, where(use_current, current, months_used + 1), explicit
        )
    return explicit
