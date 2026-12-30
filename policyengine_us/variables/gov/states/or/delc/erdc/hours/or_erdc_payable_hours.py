from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from importlib import import_module
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)


annual_earnings = import_module(
    "policyengine_us.variables.gov.states.or.delc.erdc.income.or_erdc_countable_earned_income"
).annual_earnings
monthly_bill = import_module(
    "policyengine_us.variables.gov.states.or.delc.erdc.hours.or_erdc_charged_hours"
).monthly_bill


def wage_schedule(person, period):
    """Carry each worker's positive workplace rate forward in cents."""
    name = "or_erdc_applicable_minimum_wage"
    simulation = person.simulation
    inputs = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    year = period.start.year
    rates = np.zeros((MONTHS_IN_YEAR, person.count))
    # A yearly rate starts in January. A same-date monthly entry takes priority.
    for when in sorted(inputs, key=lambda date: (date.start, date.unit == MONTH)):
        if when.start.year > year:
            break
        start = when.start.month - 1 if when.start.year == year else 0
        rate = np.rint(person(name, when).astype(float) * 100)
        rates[start:, rate > 0] = rate[rate > 0]
    return rates


def applicable_minimum_wage(person, period):
    """Each caretaker's own latest entry of the year, up to this month.

    A wage entered for January holds until the next entry. Once another family
    enters a month, Core gives everybody without an entry for it a wage of 0.
    """
    wage = person("or_erdc_applicable_minimum_wage", period)
    known = np.zeros(person.count, dtype=bool)
    latest = np.zeros_like(wage)
    january = period.this_year.first_month
    for number in range(period.start.month):
        month = january.offset(number)
        entered = reported(person, "or_erdc_applicable_minimum_wage", month)
        if entered.any():
            value = person("or_erdc_applicable_minimum_wage", month)
            latest = where(entered, value, latest)
            known |= entered
    return where(known, latest, wage)


def entered_in_month(person, name, period):
    """Each person's own entry for this very month, else 0.

    entered_values also returns a yearly entry for each month, and a yearly
    entry says nothing about the months.
    """
    nothing = np.zeros(person.count)
    if not has_input_for_period(person.simulation, name, period):
        return nothing
    month = entered_values(person, name, period)
    year = entered_values(person, name, period.this_year)
    if month is None or year is None:
        return nothing
    return np.array(
        [0.0 if m is None or m == y else float(m) for m, y in zip(month, year)]
    )


def get_or_erdc_hours_bought(person, period, p):
    """Hours that a caretaker's earnings buy at the minimum wage, up to full time.

    Infinite unless a caretaker in the unit earns less than the minimum wage. With
    two such caretakers the lower hours apply, as the lowest work hours do in
    or_erdc_caretaker_weekly_need_hours.
    """
    current_rule = period.start >= (2024, 1, 1)
    if current_rule:
        rates = wage_schedule(person, period)
        minimum_wage = rates[period.start.month - 1] / 100
    else:
        minimum_wage = applicable_minimum_wage(person, period)
    if not (minimum_wage > 0).any():
        return np.inf
    # Compare annual cents, preserving a one-cent difference after Core's
    # single-precision conversion of annual income to monthly income.
    minimum_wage = np.round(minimum_wage.astype(float), 2)
    # or_erdc_countable_earned_income drops the earnings of a caretaker under
    # 18. This limit is about the wage, so it reads the earnings themselves.
    earned_sources = p.income.countable_income.earned_sources
    weekly_hours = person("weekly_hours_worked_before_lsr", period.this_year)
    monthly_hours = weekly_hours.astype(float) * p.hours.authorized.weekly_to_monthly
    minimum_earnings = np.round(minimum_wage * monthly_hours * MONTHS_IN_YEAR, 2)
    if current_rule:
        pay, monthly = annual_earnings(person, period, earned_sources)
        earnings = max_(pay, 0) / 100
        # Annual wages can cover a midyear raise without raising January's test.
        complete = (
            (rates[0] > 0)
            & ~monthly
            & (person("employment_income", period.this_year) > 0)
        )
        annual_minimum = np.rint(monthly_hours * rates.sum(axis=0)) / 100
        minimum_earnings = where(
            complete, min_(annual_minimum, minimum_earnings), minimum_earnings
        )
        # Pay entered for this month is known, so no raise can hide in it. The
        # month's minimum is cut to whole cents, because pay is.
        entered = entered_in_month(person, "or_erdc_countable_earned_income", period)
        month_minimum = np.floor(np.round(minimum_wage * monthly_hours * 100, 4))
        earnings = where(
            entered > 0, np.rint(entered * 100) * MONTHS_IN_YEAR / 100, earnings
        )
        minimum_earnings = where(
            entered > 0, month_minimum * MONTHS_IN_YEAR / 100, minimum_earnings
        )
    else:
        monthly_pay = max_(add(person, period, earned_sources), 0).astype(float)
        earnings = np.round(monthly_pay * MONTHS_IN_YEAR, 2)
    caretaker = person("or_erdc_caretaker", period) & person(
        "or_erdc_filing_group_member", period
    )
    multiple_caretakers = person.spm_unit.sum(caretaker) > 1
    excused = multiple_caretakers & person("is_disabled", period.this_year)
    if current_rule:
        # The care exception does not exempt a worker's wages under (8)(b).
        excused &= weekly_hours <= 0
    below_minimum_wage = caretaker & ~excused & (earnings < minimum_earnings)
    hours_bought = np.full(earnings.shape, np.inf)
    np.divide(
        earnings,
        MONTHS_IN_YEAR * minimum_wage,
        out=hours_bought,
        where=below_minimum_wage,
    )
    # OAR 414-175-0075(8)(b) stops these hours at full time, before the 125 percent.
    full_time = p.hours.max_minimum_wage_hours
    np.minimum(hours_bought, full_time, out=hours_bought, where=below_minimum_wage)
    # Reading through person.spm_unit gives each member the unit's lowest value.
    return person.spm_unit.min(hours_bought)


class or_erdc_approved_payable_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    set_input = None
    unit = "hour"
    label = "Oregon ERDC total payable hours specially approved for the child"
    documentation = (
        "Enter the Department's approved total above the standard maximum "
        "for the month or year. Zero means no special approval. "
        "A zero for a month ends a yearly approval in that month."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075"
    )


class or_erdc_payable_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    label = "Oregon ERDC payable child care hours"
    defined_for = "or_erdc_eligible_child"
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        # January 2027 edition, PDF page 437
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=437",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        charged_hours = person("or_erdc_charged_hours", period)
        authorized_hours = person("or_erdc_monthly_care_hours", period)
        # OAR 414-175-0075(8)(a)(A) limits payable hours to 125 percent of the
        # authorized hours. For a caretaker who earns less than the minimum
        # wage, (8)(b) limits them to 125 percent of the hours that the
        # anticipated earnings buy at that wage.
        hours_bought = get_or_erdc_hours_bought(person, period, p)
        # Travel is already included in authorized hours under 414-175-0023.
        # Apply (8) to that authorization before the final payment ceiling.
        limit = min_(authorized_hours, hours_bought) * p.hours.payable_limit_rate
        maximum = p.hours.max_monthly
        if period.start >= (2024, 1, 1):
            # (9)-(10) change only the final ceiling for this child.
            approval = monthly_bill(person, period, "or_erdc_approved_payable_hours", 0)
            entries = entered_values(person, "or_erdc_approved_payable_hours", period)
            if entries is not None:
                # entered_values reads the month first, then the year. Another
                # child's entry for the month doesn't count here.
                approval = where([entry == 0 for entry in entries], 0, approval)
            maximum = max_(maximum, approval)
        return min_(charged_hours, min_(limit, maximum))
