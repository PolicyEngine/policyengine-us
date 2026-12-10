from policyengine_us.model_api import *


def _annual_pay(person, period, variable):
    # Explicit aggregate pay is reported pay. Otherwise use pre-response
    # pay to match the pre-response hours and avoid a feedback loop.
    if has_input_for_period(person.simulation, variable, period):
        return person(variable, period)
    return person(f"{variable}_before_lsr", period)


def _reported_work(person, period, hours_variable, pay_variable):
    simulation = person.simulation
    if not has_input_for_period(simulation, hours_variable, period):
        return -1, 0
    hours = person(hours_variable, period)
    if not has_input_for_period(simulation, pay_variable, period):
        return hours, 0
    return hours, person(pay_variable, period)


def _meets_wage_floor(pay, hours, minimum_wage):
    required_pay = np.asarray(hours, dtype=np.float64) * minimum_wage
    # Allow for float32 input precision without rounding the wage floor
    # to a whole cent or accepting a cent less than required.
    rounding_error = min_(abs(required_pay) * np.finfo(np.float32).eps, 0.005)
    return np.asarray(pay, dtype=np.float64) >= required_pay - rounding_error


def _annual_work_hours(
    person, year, minimum_wage, current_employee_hours, recent_business_hours
):
    hours = max_(person("weekly_hours_worked_before_lsr", year), 0)
    weeks_worked = person("weeks_worked", year)
    # Zero also represents missing weeks in the annual input.
    weeks = where(weeks_worked > 0, weeks_worked, WEEKS_IN_YEAR)
    wages = _annual_pay(person, year, "employment_income")
    business_income = _annual_pay(person, year, "self_employment_income")
    sstb_income = _annual_pay(person, year, "sstb_self_employment_income")
    business_profit = business_income.astype(np.float64) + sstb_income

    reported_business_hours = person("ut_ccap_weekly_self_employment_hours", year)
    has_business_income = (business_income != 0) | (sstb_income != 0)
    # Annual records can assign the whole schedule when there is only one
    # source. Mixed earnings need an hours split before either is tested.
    has_employee_work = (wages != 0) | (current_employee_hours > 0)
    has_business_work = has_business_income | (recent_business_hours > 0)
    single_source = ~(has_employee_work & has_business_work)
    has_split = (reported_business_hours >= 0) & (reported_business_hours <= hours)
    business_hours = where(
        has_split, reported_business_hours, where(wages == 0, hours, 0)
    ).astype(np.float64)
    employee_hours = hours - business_hours
    has_schedule = has_split | ((reported_business_hours == -1) & single_source)
    return (
        where(
            has_schedule
            & _meets_wage_floor(wages, employee_hours * weeks, minimum_wage),
            employee_hours,
            0,
        ),
        where(
            has_schedule
            & _meets_wage_floor(business_profit, business_hours * weeks, minimum_wage),
            business_hours,
            0,
        ),
    )


def _qualifying_work_hours(person, period, parameters):
    minimum_wage = parameters(period).gov.dol.minimum_wage
    employee_hours, employee_pay = _reported_work(
        person, period, "ut_ccap_employment_hours", "ut_ccap_employment_pay"
    )
    # DWS checks the minimum wage in each of the three most recent full
    # months of business records. Convert their combined hours to weekly hours.
    has_business_records = False
    all_months_qualify = True
    business_hours = 0
    days = 0
    for offset in (1, 2, 3):
        month = period.offset(-offset)
        hours, profit = _reported_work(
            person,
            month,
            "ut_ccap_self_employment_hours",
            "ut_ccap_self_employment_profit",
        )
        has_business_records = has_business_records | (hours >= 0)
        all_months_qualify = all_months_qualify & (
            (hours >= 0)
            & (
                (hours == 0)
                | _meets_wage_floor(
                    profit, hours, parameters(month).gov.dol.minimum_wage
                )
            )
        )
        business_hours = business_hours + max_(hours, 0)
        days += month.size_in_days

    annual_employee_hours, annual_business_hours = _annual_work_hours(
        person, period.this_year, minimum_wage, employee_hours, business_hours
    )
    employee_qualifying_hours = where(
        employee_hours >= 0,
        where(
            _meets_wage_floor(employee_pay, employee_hours, minimum_wage),
            employee_hours * 7 / period.size_in_days,
            0,
        ),
        annual_employee_hours,
    )

    business_qualifying_hours = where(
        has_business_records,
        where(all_months_qualify, business_hours * 7 / days, 0),
        annual_business_hours,
    )
    return employee_qualifying_hours + business_qualifying_hours


class ut_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Utah CCAP activity eligible"
    definition_period = MONTH
    defined_for = StateCode.UT
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20251101.pdf#page=65",
        "https://jobs.utah.gov/customereducation/services/childcare/occsubsidyfact.pdf#page=1",
        "https://jobs.utah.gov/customereducation/services/childcare/employmentsupport.html",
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
        return hours_eligible | meets_ccdf
