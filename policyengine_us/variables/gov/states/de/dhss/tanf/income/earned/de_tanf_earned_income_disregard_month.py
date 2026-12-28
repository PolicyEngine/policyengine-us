from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_unit_is_unsettled import (
    is_unsettled,
)

# The lists of TANF earnings and the age limits have no values before this month.
FIRST_COUNTED_MONTH = instant("2010-07-01")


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
    # Zero can also mean that another household entered its earnings for that
    # month. Round the gap, because amounts are stored in single precision.
    low_earnings = (earnings > 0) & (np.round(earnings - p.work_expense, 3) <= 0)
    first_phase = value <= p.earned_income_disregard.percentage_months
    # When a place in the unit is open, the new months could raise the grant
    # above the manual's amount.
    unsettled = is_unsettled(person, following, parameters)
    counted = where(low_earnings & first_phase & ~unsettled, 0, value)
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
        "suspensions. Supply the month directly to advance it through "
        "December. With recorded receipt, it carries into the next year. "
        "Without a record or receipt history, zero allows both disregards. "
        "A month with earnings of $90 or less doesn't count as one of the "
        "first 4 months, and the 4 months start again. After a month supplied "
        "directly, that needs entries that settle who is in the assistance "
        "unit (see de_tanf_unit_is_unsettled). A month without earnings "
        "doesn't start them again there, because earnings that one household "
        "enters for a month read as zero for the others. After a month "
        "without work, supply 1 for the next month with earnings."
    )

    def formula(person, period, parameters):
        simulation = person.simulation
        holder = simulation.get_holder("de_tanf_earned_income_disregard_month")
        entered = holder.get_input_periods(simulation.branch_name)
        previous = max(
            (
                m
                for m in entered
                if m.unit == MONTH
                and m.start.year == period.start.year
                and m.start < period.start
            ),
            default=None,
        )
        explicit = np.zeros(person.count, dtype=int)
        if previous is not None:
            explicit = person("de_tanf_earned_income_disregard_month", previous)
            month = previous
            while month.start < period.start:
                explicit = advance_entered_month(person, month, explicit, parameters)
                month = month.offset(1, MONTH)

        receipt_months = {
            month
            for name in ("is_tanf_enrolled", "receives_tanf")
            for month in simulation.get_holder(name).get_input_periods(
                simulation.branch_name
            )
            if month.unit == MONTH and FIRST_COUNTED_MONTH <= month.start < period.start
        }
        recorded_months = {
            month
            for month in entered
            if month.unit == MONTH and FIRST_COUNTED_MONTH <= month.start < period.start
        }
        months_used = np.zeros(person.count, dtype=int)
        if not receipt_months:
            return explicit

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
                (
                    person.spm_unit("is_tanf_enrolled", month)
                    | person.spm_unit("receives_tanf", month)
                )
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
                # The case record replaces the count, also in the next year.
                recorded = person("de_tanf_earned_income_disregard_month", month)
                months_used = where(
                    recorded > 0, min_(recorded, disregard.flat_months), months_used
                )
                no_receipt_months = where(recorded > 0, 0, no_receipt_months)
            month = month.offset(1, MONTH)

        return where((explicit > 0) | ~has_receipt, explicit, months_used + 1)
