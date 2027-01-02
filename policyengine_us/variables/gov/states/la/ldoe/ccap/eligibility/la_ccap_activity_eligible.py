from policyengine_us.model_api import *
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.gov.states.la.ldoe.ccap.eligibility._work_hours import (
    has_unclear_hours,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def storage_error(amount):
    return np.spacing(np.abs(amount).astype(np.float32)).astype(float) / 2


def as_entered(amount):
    """An amount stored in 32 bits, and the most that storage can have moved it.

    An amount entered with two decimals is read exactly.
    """
    half_step = storage_error(amount)
    two_decimals = np.round(amount, 2)
    exact = np.abs(amount - two_decimals) <= half_step
    return where(exact, two_decimals, amount), where(exact, 0, half_step)


def amount_before_response(person, variable, response, year):
    """Hours or pay before the labor supply response."""
    total = person(variable, year).astype(float)
    amount = total - person(response, year)
    # The stored total is rounded once more. Where only that rounding
    # separates the two, use the amount entered.
    entered = person(PRE_RESPONSE_INPUTS[variable], year).astype(float)
    return where(np.abs(amount - entered) <= storage_error(total), entered, amount)


def from_monthly_hours(hours):
    # A whole number of hours a month converted to weekly hours, reported
    # directly, to within one unit in the fifth decimal, or rounded to four.
    monthly = np.round(hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR)
    weekly = monthly * MONTHS_IN_YEAR / WEEKS_IN_YEAR
    error = storage_error(hours)
    return (np.abs(hours - weekly) <= 0.00001 + error) | (
        np.abs(hours - np.round(weekly, 4)) <= error
    )


def meets_minimum(stored, entered, error, hours, weeks, wage):
    paid_hours, moved = as_entered(hours)
    minimum = paid_hours * weeks * wage
    # Reading one source as cents can lose part of a split payment. Only
    # hours converted from monthly totals get the half-cent rounding.
    return (
        (stored >= minimum)
        | (entered >= minimum - error - 1e-6)
        | (
            (moved > 0)
            & from_monthly_hours(hours)
            & (np.round(stored - minimum, 2) >= 0)
        )
    )


def own_report(person, name, period):
    """A monthly yes or no from the person's own last entry this year, if any.

    Core carries an entry on only until somebody else enters a later month.
    Returns the answer and whether the person has such an entry.
    """
    report = person(name, period)
    known = np.zeros(person.count, dtype=bool)
    for back in range(period.start.month):
        month = period.offset(-back, "month")
        entries = entered_values(person, name, month)
        if entries is None:
            return report, reported(person, name, month)
        entered = np.array([entry is not None for entry in entries])
        own = np.array([bool(entry) for entry in entries])
        if not entered.any() and has_input_for_period(person.simulation, name, month):
            # set_input supplied the whole month after the situation was built.
            own = person(name, month)
            entered[:] = True
        report = where(entered & ~known, own, report)
        known |= entered
    return report, known


def says_no(person, period):
    """Whether the person's own entry denies training, study or a disability.

    policyengine.org enters a no for every blank of a variable without a formula.
    So a no to training or a disability counts only if somebody in the home still
    has a blank there. It leaves a blank for full-time study, which has a formula.
    """
    year = period.this_year
    in_training, knows_training = own_report(person, "is_in_work_program", period)
    knows_disability = reported(person, "is_disabled", year)
    has_blank = person.spm_unit.any(~(knows_training & knows_disability))
    no_training = knows_training & ~in_training
    no_disability = knows_disability & ~person("is_disabled", year)
    no_study = reported(person, "is_full_time_student", year)
    no_study &= ~person("is_full_time_student", year)
    return no_study | (has_blank & (no_training | no_disability))


def idle_claimed_parents(person, period, hours, required, estimated):
    """Grown dependents who show too few hours for the child they are a parent of.

    Every child in care must name the person. If only some do, the home may
    hold two households, and the test of section 509 can't be split. The
    person's own record must also answer: with some hours, but too few, or with
    a no (see says_no). Zero hours alone fit somebody in training too.
    ``estimated`` says that la_ccap_minimum_wage_weekly_hours is left out.
    """
    year = period.this_year
    spm_unit = person.spm_unit
    units = spm_unit.reference_entity.members_entity_id
    in_care = person("la_ccap_monthly_days", period) > 0
    eligible_child = person("la_ccap_eligible_child", period)
    child = where(spm_unit.any(in_care), in_care, eligible_child)
    named_by = np.zeros(person.count)
    for row in co_resident_parent_indices(person, year):
        link = child & (row >= 0) & (units[row] == units)
        named_by += np.bincount(row[link], minlength=person.count)
    parent_of_all = (named_by > 0) & (named_by == spm_unit.sum(child))
    # These entries leave open whether the parent meets or needs the test:
    # training or study, work without usual hours, and a disability, which
    # receipt of SSDI, SSI or a high veterans' rating establishes (509.A.5.a).
    # Benefits for a disability on a parent's record stand under dependents or
    # survivors. Another home's entry of a calculated amount stores zero here, so
    # read every name.
    unsettled = person("ssi", period) > 0
    # Sections 512.A and 519: stopping training does not end certification
    # before the first redetermination. Keep earlier training this year.
    for name in ("is_in_work_program", "is_snap_work_program_participant"):
        for back in range(period.start.month):
            unsettled |= own_report(person, name, period.offset(-back, "month"))[0]
    unsettled |= own_report(person, "receives_ssi", period)[0]
    for name in (
        "weekly_snap_work_program_hours",
        "medicaid_community_engagement_work_program_hours",
        "medicaid_community_engagement_less_than_half_time_education_hours",
        "social_security_disability",
        "social_security_disability_reported",
        "social_security_dependents",
        "social_security_dependents_reported",
        "social_security_survivors",
        "social_security_survivors_reported",
    ):
        unsettled |= person(name, year) > 0
    # A total alone doesn't say what it is paid for. A retirement benefit does.
    total = person("social_security", year)
    unsettled |= total > person("social_security_retirement", year)
    for name in (
        "is_full_time_student",
        "is_full_time_college_student",
        "is_part_time_college_student",
        # Another home's full-time student entry can suppress the K-12 formula link.
        "is_in_k12_school",
        "is_in_secondary_school",
        "four_year_college_student",
        "technical_institution_student",
        "is_snap_work_incentive_student",
        "is_snap_employment_training_student",
        "is_snap_employment_training_or_work_incentive_student",
        "is_disabled",
        "is_blind",
        "is_fully_disabled_service_connected_veteran",
        "is_permanently_disabled_veteran",
        "is_va_100_percent_permanent_service_connected_disabled_veteran",
        "is_permanently_and_totally_disabled",
        "is_incapable_of_self_care",
        "meets_ssi_disability_criteria",
    ):
        unsettled |= person(name, year)
    has_work = np.zeros(person.count, dtype=bool)
    for name in (
        "employment_income_before_lsr",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
        "farm_operations_income",
        "partnership_self_employment_net_earnings",
        "hours_worked_last_week",
        "monthly_hours_worked",
    ):
        has_work |= person(name, year) != 0
    unsettled |= estimated & (hours == 0) & has_work
    grown = ~person("is_child", year)
    answered = (hours > 0) | says_no(person, period)
    return grown & parent_of_all & (hours < required) & answered & ~unsettled


class la_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP activity eligible"
    reference = (
        "https://doe.louisiana.gov/docs/default-source/academics/bulletin-139.pdf?Status=Master&sfvrsn=f94813df_2#page=4",
        "https://doe.louisiana.gov/docs/default-source/academics/bulletin-139.pdf?Status=Master&sfvrsn=f94813df_2#page=22",
        "https://doe.louisiana.gov/docs/default-source/child-care-providers/b-1110-eligibility-factor--employment-and-training.pdf#page=2",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        gov = parameters(period).gov
        p = gov.states.la.ldoe.ccap
        person = spm_unit.members
        year = period.this_year
        role = person("la_ccap_household_role", period)
        possible_spouse = role == role.possible_values.POSSIBLE_SPOUSE
        is_head_or_spouse = (
            role == role.possible_values.HEAD_OR_SPOUSE
        ) | possible_spouse
        # Once anybody enters is_full_time_student, Core stores false for everybody
        # without an entry. Their school and college entries still count.
        attends = (
            person("is_full_time_college_student", year)
            | person("is_in_secondary_school", year)
            | person("is_in_k12_school", year)
        )
        entered_student = reported(person, "is_full_time_student", year)
        # The same false can make a grown child in college the filer's spouse. Keep
        # the stored answer for that person, unless an entry names the spouse.
        misplaced = (
            person("is_tax_unit_spouse", year)
            & (person("age", year) < gov.irs.dependent.ineligible_age.student)
            & ~reported(person, "is_tax_unit_spouse", year)
        )
        student = person("is_full_time_student", year) | (
            attends & ~entered_student & ~misplaced
        )
        disabled = person("is_disabled", year)
        # LAC 28:CLXV.509.A.5.d reduces the hours requirement for households
        # that qualify for special needs child care (§103).
        special_needs = person("la_ccap_special_needs_child", period)
        has_special_needs_child = spm_unit.any(
            special_needs & (role != role.possible_values.NON_MEMBER)
        )
        required_hours = where(
            has_special_needs_child,
            p.activity.special_needs_weekly_hours,
            p.activity.weekly_hours,
        )
        # LAC 28:CLXV.509.A.5.a: 20 hours per week of employment, training, or
        # education, or full-time student status; waived for disabled adults
        # (§509.A.5.a) — each adult must meet the requirement per the TEMP
        # definition in §103. The 90-day job-search waiver is a time-limited
        # certification state we don't model.
        # LAC 28:CLXV.509.A.5.a.i counts work hours paid at or above the
        # federal minimum hourly wage.
        verified_hours = person("la_ccap_minimum_wage_weekly_hours", period)
        # Annual totals can only estimate a single rate across all hours.
        hours = person("weekly_hours_worked", year).astype(float)
        weeks = person("weeks_worked", year)
        weeks = where(weeks > 0, weeks, WEEKS_IN_YEAR)
        # The rate of pay is the one after a labor supply response. The response
        # changes hours in proportion to wages and to self-employment and service
        # business income. If that leaves the rate as it was, test the hours and
        # the pay before it, which are rounded once less. Farm income and
        # partnership earnings take no part in it, so beside them it can move the
        # rate, and the hours and the pay after it are tested.
        #
        # In this test, a loss counts as no pay and takes nothing from the pay of
        # other work. Hours are not split by source, so the hours spent in the
        # losing business still raise the minimum. The two groups below keep the
        # test that takes a loss off other business income.
        hours_before = amount_before_response(
            person,
            "weekly_hours_worked",
            "weekly_hours_worked_behavioural_response",
            year,
        )
        pay_before, pay_after = [], []
        total_before = total_after = 0
        error_before = error_after = 0
        for source in p.income.wage_sources + p.income.self_employment_sources:
            after = person(source, year).astype(float)
            before = after
            if source in PRE_RESPONSE_INPUTS:
                before = amount_before_response(
                    person, source, f"{source}_behavioral_response", year
                )
            pay_before.append(max_(before, 0))
            pay_after.append(max_(after, 0))
            total_before = total_before + pay_before[-1]
            total_after = total_after + pay_after[-1]
            error_before = error_before + storage_error(pay_before[-1])
            error_after = error_after + storage_error(pay_after[-1])
        # Bound the rounding of each factor in the two cross products.
        rate_error = (
            error_after * hours_before
            + total_after * storage_error(hours_before)
            + error_before * hours
            + total_before * storage_error(hours)
        )
        same_rate = (hours_before > 0) & (
            np.abs(total_after * hours_before - total_before * hours) <= rate_error
        )
        # Hours and pay are stored in 32 bits. Amounts with two decimals are read
        # as entered. For a longer decimal of pay, allow what storage can have
        # moved it, which is under half a cent a year for pay near $7.25 an hour.
        # $0.000001 covers the last digits of the sums.
        paid_hours = where(same_rate, hours_before, hours)
        annual_pay = stored_pay = 0
        allowance = 0
        for before, after in zip(pay_before, pay_after):
            stored = where(same_rate, before, after)
            pay, moved = as_entered(stored)
            annual_pay = annual_pay + pay
            stored_pay = stored_pay + stored
            allowance = allowance + moved
        meets_wage_floor = meets_minimum(
            stored_pay, annual_pay, allowance, paid_hours, weeks, gov.dol.minimum_wage
        )
        # In two groups a business loss still offsets the adult's other business
        # income, because the inputs do not settle the case. In the first, they
        # do not show who is in the household. A person aged 18 or older who is
        # another member of it shows that too. In the second, an adult with a
        # loss works less than twice the required hours in all, so neither kind
        # of work need have the required hours.
        # la_ccap_minimum_wage_weekly_hours settles the second.
        required = spm_unit.project(required_hours)
        grown_member = (role == role.possible_values.OTHER_MEMBER) & ~person(
            "is_child", year
        )
        unclear_home = spm_unit.project(spm_unit.any(possible_spouse | grown_member))
        unclear_hours = has_unclear_hours(person, period, parameters, required)
        wages = add(person, year, p.income.wage_sources).astype(float)
        business = max_(add(person, year, p.income.self_employment_sources), 0)
        net_pay = wages + business
        net_entered, net_error = as_entered(net_pay)
        net_meets = meets_minimum(
            net_pay, net_entered, net_error, hours, weeks, gov.dol.minimum_wage
        )
        meets_wage_floor = where(
            unclear_home | unclear_hours, net_meets, meets_wage_floor
        )
        estimated_hours = where(meets_wage_floor, hours, 0)
        countable_hours = where(verified_hours >= 0, verified_hours, estimated_hours)
        # The rule asked for 30 hours until December 2016. An adult whose place the
        # inputs do not show, and who does not claim a child in care, may well be
        # outside the household. So before 2017 the lower hours of the later rule
        # apply to that adult.
        if period.start.year < 2017:
            later = parameters("2017-01-01").gov.states.la.ldoe.ccap.activity
            later_hours = where(
                has_special_needs_child,
                later.special_needs_weekly_hours,
                later.weekly_hours,
            )
            claims_care = person.tax_unit.any(
                person("la_ccap_monthly_days", period) > 0
            )
            required = where(
                possible_spouse & ~claims_care,
                spm_unit.project(later_hours),
                required,
            )
        meets_work_requirement = countable_hours >= required
        meets = meets_work_requirement | student | disabled
        failing = is_head_or_spouse & ~meets
        # LAC 28:CLXV.103 and 509.A.5.a: a grown parent in the home is the head of
        # household, whoever claims the parent as a dependent. The edition of
        # April 2025 is the oldest one read for this.
        if (period.start.year, period.start.month) >= (2025, 4):
            estimated = verified_hours < 0
            stated_hours = where(estimated, hours_before, verified_hours)
            failing |= ~is_head_or_spouse & idle_claimed_parents(
                person, period, stated_hours, required, estimated
            )
        failing_adults = spm_unit.sum(failing)
        # §509.A.5.b waives the requirement for homeless parents.
        homeless = spm_unit.household("is_homeless", year)
        return (failing_adults == 0) | homeless
