from policyengine_core import periods
from policyengine_core.periods import instant

from policyengine_us.model_api import *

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
    monthly, annual, starting = [], [], []
    for row in rows or [source]:
        values = row.get(name)
        if not isinstance(values, dict):
            values = {str(default): values}
        # Core reads 2026-01, month:2026-01 and month:2026-01:1 as one month.
        entered = [
            periods.period(key if isinstance(key, int) else str(key))
            for key, value in values.items()
            if value is not None
        ]
        entered = [p for p in entered if p.unit in (MONTH, YEAR)]
        one_month = [p.unit == MONTH and p.size == 1 for p in entered]
        monthly.append(
            any(one and p.start == period.start for one, p in zip(one_month, entered))
        )
        annual.append(
            any(
                not one and p.start <= period.start <= p.stop
                for one, p in zip(one_month, entered)
            )
        )
        starting.append(any(p.start == period.start for p in entered))
    # Axes repeat the original block of households in input order.
    return (
        np.resize(monthly, population.count),
        np.resize(annual, population.count),
        np.resize(starting, population.count),
        bool(rows) or name in source,
    )


def received_tanf(spm_unit, period):
    enrolled = spm_unit("is_tanf_enrolled", period)
    reported = spm_unit("receives_tanf", period)
    monthly, annual, _, _ = _entry_masks(spm_unit, "is_tanf_enrolled", period)
    # Without row provenance a stored false may be another family's padding.
    return enrolled | (reported & ~(monthly | annual))


def _record(person, month):
    monthly, annual, starting, has_entries = _entry_masks(person, CYCLE, month)
    value = person(CYCLE, month)
    if not has_entries:
        return value
    if np.any(monthly | annual):
        # An entry for a longer period counts once, in its first month.
        return where(starting, value, 0)
    # Nobody's row covers this month, so nothing here is another worker's
    # padding: a program or a chart axis stored these values. A record
    # stored for the whole year repeats in each month and counts once.
    simulation = person.simulation
    stored = simulation.get_holder(CYCLE).get_input_periods(simulation.branch_name)
    before = month.offset(-1, MONTH)
    if month.start.month != 1 and before in stored:
        return where(person(CYCLE, before) == value, 0, value)
    return value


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
        "only for the month supplied. Annual entries apply in January only. "
        "Without original inputs, stored values are used. With receipt history, later "
        "events advance the cycle across years. Without history an entry "
        "advances through December. Supply monthly wages for uneven pay. "
        "Without a record or receipt history, zero allows both disregards."
    )

    def formula(person, period, parameters):
        return effective_month(person, period, parameters)


def effective_month(person, period, parameters):
    """Include this earner's record even when an input bypasses the formula."""
    simulation = person.simulation
    entered = simulation.get_holder(CYCLE).get_input_periods(simulation.branch_name)
    recorded_months = {
        m
        for m in entered
        if m.unit == MONTH and FIRST_COUNTED_MONTH <= m.start <= period.start
    }
    explicit = np.zeros(person.count, dtype=int)
    current = _record(person, period) if period in recorded_months else explicit
    for month in sorted(recorded_months):
        if month.start.year == period.start.year:
            value = _record(person, month)
            explicit = where(
                value > 0, value + period.start.month - month.start.month, explicit
            )

    receipt_months = {
        month
        for name in ("is_tanf_enrolled", "receives_tanf")
        for month in simulation.get_holder(name).get_input_periods(
            simulation.branch_name
        )
        if month.unit == MONTH and FIRST_COUNTED_MONTH <= month.start < period.start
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
                recorded = _record(person, month)
                use_record = (recorded > 0) & ~exhausted
                months_used = where(
                    use_record, min_(recorded, disregard.flat_months), months_used
                )
                no_receipt_months = where(use_record, 0, no_receipt_months)
            month = month.offset(1, MONTH)

        use_current = (current > 0) & (months_used < disregard.flat_months)
        return where(
            has_receipt, where(use_current, current, months_used + 1), explicit
        )
    return explicit
