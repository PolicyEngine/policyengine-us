from policyengine_us.model_api import *


def _annual_pay(person, period, variable):
    # Explicit aggregate pay is reported pay. Otherwise use pre-response
    # pay to match the pre-response hours and avoid a feedback loop.
    if has_input_for_period(person.simulation, variable, period):
        return person(variable, period)
    return person(f"{variable}_before_lsr", period)


def _monthly_entry(person, period, variable):
    """Identify explicit monthly zeros before Core fills other people's rows."""
    simulation = person.simulation
    holder = simulation.get_holder(variable)
    branch = holder._branch_storing(period, simulation.branch_name)
    # The shared Holder hook records full set_input writes under their
    # original period, and removes the marker when a branch drops its input.
    if (branch, period) in getattr(holder, "_ltss_set_inputs", ()):
        return True
    entry = getattr(holder, "_ut_ccap_rows", {}).get((branch, str(period)))
    if entry is None:
        return False
    stride, rows = entry
    return np.isin(np.arange(person.count) % stride, list(rows))


def _reported_work(person, period, hours_variable, pay_variable):
    simulation = person.simulation
    if not has_input_for_period(simulation, hours_variable, period):
        return -1, 0
    if not has_input_for_period(simulation, pay_variable, period):
        return -1, 0
    # Missing hours are negative. Core divides genuine annual totals over
    # the year. A yearly zero or an untraceable zero may be a website default.
    hours = person(hours_variable, period)
    pay = person(pay_variable, period)
    paid_or_reported = (pay != 0) | _monthly_entry(person, period, pay_variable)
    return where(paid_or_reported, hours, -1), pay


def _hours(value):
    # Recover e.g. 15.13 only if it gives the same stored hours. Keep
    # finer schedules intact instead of rounding the required wage.
    stored = np.asarray(value)
    hours = stored.astype(np.float64)
    hundredths = np.round(hours, 2)
    return where(hundredths.astype(stored.dtype) == stored, hundredths, hours)


def _cents(value):
    return np.rint(np.asarray(value, dtype=np.float64) * 100)


def _pays_the_minimum(pay, required):
    # Wages come in whole cents. So pay less than half a cent under hours times
    # the minimum wage is enough, and binary arithmetic can't fail exact pay.
    return np.rint((required - pay) * 1_000) < 5


def _annual_work_hours(
    person,
    year,
    minimum_wage,
    current_employee_hours,
    recent_business_hours,
    has_business_records,
):
    hours = max_(_hours(person("weekly_hours_worked_before_lsr", year)), 0)
    weeks_worked = person("weeks_worked", year)
    # Zero also represents missing weeks in the annual input.
    weeks = where(weeks_worked > 0, weeks_worked, WEEKS_IN_YEAR)
    wage_cents = _cents(_annual_pay(person, year, "employment_income"))
    profit_cents = (
        _cents(_annual_pay(person, year, "self_employment_income"))
        + _cents(_annual_pay(person, year, "sstb_self_employment_income"))
        + _cents(person("partnership_self_employment_net_earnings", year))
        + _cents(person("farm_operations_income", year))
    )

    reported_business_hours = _hours(
        person("ut_ccap_weekly_self_employment_hours", year)
    )
    # Manual 330-2 tests each parent. With only an annual total schedule,
    # retain the combined rate without letting business losses offset wages.
    combined_pay = (max_(wage_cents, 0) + max_(profit_cents, 0)) / 100
    has_employee_work = (wage_cents != 0) | (current_employee_hours > 0)
    has_business_work = (profit_cents != 0) | (
        has_business_records & (recent_business_hours > 0)
    )
    has_split = (reported_business_hours >= 0) & (reported_business_hours <= hours)
    annual_only = (current_employee_hours < 0) & np.logical_not(has_business_records)
    combined = ~has_split & (annual_only | (has_employee_work & has_business_work))
    combined_meets_floor = _pays_the_minimum(combined_pay, hours * weeks * minimum_wage)
    business_hours = where(
        has_split,
        reported_business_hours,
        where(has_business_work & ~combined, hours, 0),
    ).astype(np.float64)
    employee_hours = hours - business_hours
    return (
        combined,
        has_employee_work & has_business_work,
        employee_hours,
        business_hours,
        where(
            where(
                combined,
                combined_meets_floor,
                _pays_the_minimum(
                    wage_cents / 100, employee_hours * weeks * minimum_wage
                ),
            ),
            employee_hours,
            0,
        ),
        where(
            _pays_the_minimum(
                profit_cents / 100, business_hours * weeks * minimum_wage
            ),
            business_hours,
            0,
        ),
    )


def _qualifying_work_hours(person, period, parameters):
    minimum_wage = parameters(period).gov.dol.minimum_wage
    employee_hours, employee_pay = _reported_work(
        person, period, "ut_ccap_employment_hours", "ut_ccap_employment_pay"
    )
    # R986-700-709(2)(c) and manual 426-8 use the full three-month period.
    has_business_records = True
    business_cents = 0
    required_pay = 0
    business_hours = 0
    for offset in (1, 2, 3):
        month = period.offset(-offset)
        hours, profit = _reported_work(
            person,
            month,
            "ut_ccap_self_employment_hours",
            "ut_ccap_self_employment_profit",
        )
        has_business_records = has_business_records & (hours >= 0)
        hours = _hours(hours)
        # Recover cents per monthly source before adding profits and losses.
        business_cents = business_cents + _cents(profit)
        required_pay = required_pay + hours * parameters(month).gov.dol.minimum_wage
        business_hours = business_hours + hours

    (
        combined,
        mixed_work,
        usual_employee_hours,
        usual_business_hours,
        annual_employee_hours,
        annual_business_hours,
    ) = _annual_work_hours(
        person,
        period.this_year,
        minimum_wage,
        employee_hours,
        business_hours,
        has_business_records,
    )
    # R986-700-709(2)(a)-(b) tests average weekly hours. Convert records
    # using manual 620-1 only when the source has no usual schedule.
    weeks = parameters(
        period
    ).gov.states.ut.dwf.ccap.rates.participation_hours.weeks_per_month
    employee_hours = _hours(employee_hours)
    employee_pay = _cents(employee_pay) / 100
    # A current week replaces the usual week only inside a complete,
    # minimum-wage-qualified record. A mixed job still needs its annual split.
    current = -1
    if has_input_for_period(person.simulation, "ut_ccap_current_weekly_hours", period):
        current = person("ut_ccap_current_weekly_hours", period)
    use_current = (current >= 0) & ~mixed_work
    employee_qualifying_hours = where(
        ~combined & (employee_hours >= 0),
        where(
            (employee_hours > 0)
            & _pays_the_minimum(employee_pay, employee_hours * minimum_wage),
            select(
                [use_current, usual_employee_hours > 0],
                [current, usual_employee_hours],
                default=employee_hours / weeks,
            ),
            0,
        ),
        annual_employee_hours,
    )

    business_qualifying_hours = where(
        ~combined & has_business_records,
        where(
            (business_hours > 0)
            & _pays_the_minimum(business_cents / 100, required_pay),
            select(
                [use_current, usual_business_hours > 0],
                [current, usual_business_hours],
                default=business_hours / (3 * weeks),
            ),
            0,
        ),
        annual_business_hours,
    )
    return employee_qualifying_hours + business_qualifying_hours


class ut_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Utah CCAP activity eligible"
    documentation = (
        "Whether the parents work enough hours, each at the federal minimum wage or "
        "more, or meet the approved-activity test. A blank weeks_worked counts as "
        "52 weeks, so enter the weeks of a parent who worked only part of the year. "
        "At application and annual review, use current job hours and pay or all "
        "three prior months of business hours and net profits for the wage test. "
        "Incomplete records use annual earnings, combined for mixed work without "
        "a usable split. Enter unpaid months explicitly because yearly zero pay "
        "can be a default. For a single source, report a changed average week "
        "in ut_ccap_current_weekly_hours. Otherwise report usual weekly hours. "
        "From April 2026, report enrollment for each covered month (or the "
        "whole year if applicable) and mark the review month. Participation "
        "is protected between reviews."
    )
    definition_period = MONTH
    defined_for = StateCode.UT
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/600_Issuances_and_Payments/620-1_Needs_Test_-_ESCC.htm",
        "https://jobs.utah.gov/customereducation/services/childcare/occsubsidyfact.pdf#page=1",
        "https://jobs.utah.gov/customereducation/services/childcare/employmentsupport.html",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/Obsolete_Policy/Obsolete_300/O330/Obsolete_330-2_%284_1_26_to_7_31_26%29__ESCC_Participation.htm",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/300_Participation_Requirements/330-2_ESCC_Participation.htm",
        "https://rules.utah.gov/wp-content/uploads/uac20_01.pdf#page=280",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.eligibility
        person = spm_unit.members
        # R986-700-709 applies its work requirements to the CC client
        # identified by ut_ccap_is_client per R986-700-702(2), including
        # foster parents, who are subject to the same work requirements as
        # any other client (R986-700-702(2)(a)). Co-resident adults who
        # are not the client stay excluded from the hours test.
        is_client = person("ut_ccap_is_client", period.this_year)
        qualifying_hours = _qualifying_work_hours(person, period, parameters)
        client_count = spm_unit.sum(is_client)
        lowest_client_hours = spm_unit.min(where(is_client, qualifying_hours, np.inf))
        highest_client_hours = spm_unit.max(where(is_client, qualifying_hours, 0))
        # A single parent must be employed an average of at least 15 hours
        # per week (R986-700-709(2)(a)(i)); in a two-parent household, one
        # parent must average at least 30 hours per week and the other at
        # least 15 (R986-700-709(2)(b)(i)(A)).
        single_parent_eligible = highest_client_hours >= p.single_parent_min_hours
        both_parents_working_eligible = (
            highest_client_hours >= p.two_parent_second_min_hours
        ) & (lowest_client_hours >= p.two_parent_first_min_hours)
        # A two-parent household also qualifies when one parent is employed
        # and the other parent cannot provide care for the child because of
        # a physical, emotional, or mental incapacity (R986-700-709(2)(b)(i)(B)
        # and (4)(a)(iii)); is_disabled proxies the Department-verified
        # incapacity. The pathway is activity-linked: every non-disabled
        # parent must meet the single-parent hours requirement and at least
        # one parent must meet it, so a household of only non-working
        # disabled parents does not qualify.
        is_disabled = person("is_disabled", period.this_year)
        has_disabled_parent = spm_unit.any(is_client & is_disabled)
        able_parent_below_hours = (
            is_client & ~is_disabled & (qualifying_hours < p.single_parent_min_hours)
        )
        incapacitated_parent_eligible = (
            has_disabled_parent
            & (spm_unit.sum(able_parent_below_hours) == 0)
            & single_parent_eligible
        )
        two_parent_eligible = (
            both_parents_working_eligible | incapacitated_parent_eligible
        )
        hours_eligible = select(
            [client_count == 1, client_count > 1],
            [single_parent_eligible, two_parent_eligible],
            default=False,
        )
        # Fall back to the CCDF activity-test input for approved activities
        # not individually modeled, such as the education and training
        # pathway (R986-700-711).
        meets_ccdf = spm_unit("meets_ccdf_activity_test", period.this_year)
        eligible = hours_eligible | meets_ccdf
        # Manual 330-2 protects the determination for 365 days. Use reported
        # status rather than inferring a review from a change in earnings.
        if period.start >= (2026, 4, 1) and has_input_for_period(
            spm_unit.simulation, "ut_ccap_enrolled", period
        ):
            enrolled = spm_unit("ut_ccap_enrolled", period)
            if has_input_for_period(
                spm_unit.simulation, "ut_ccap_at_redetermination", period
            ):
                enrolled = enrolled & ~spm_unit("ut_ccap_at_redetermination", period)
            return eligible | enrolled
        return eligible
