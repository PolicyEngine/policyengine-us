from policyengine_us.model_api import *
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


def half_storage_step(amount):
    """The most that storing an amount in 32 bits can move it."""
    return np.spacing(np.abs(amount).astype(np.float32)).astype(float) / 2


def amount_before_response(person, variable, response, year):
    """Hours or pay before the labor supply response."""
    amount = person(variable, year).astype(float) - person(response, year)
    # The stored total is rounded once more. Where only that rounding
    # separates the two, use the amount entered.
    entered = person(PRE_RESPONSE_INPUTS[variable], year).astype(float)
    return where(np.isclose(amount, entered, rtol=1e-6, atol=0), entered, amount)


class la_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Louisiana CCAP activity eligible"
    reference = (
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
        student = person("is_full_time_student", year)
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
        hours = person("weekly_hours_worked", year)
        weeks = person("weeks_worked", year)
        weeks = where(weeks > 0, weeks, WEEKS_IN_YEAR)
        # A labor supply response changes hours in proportion to wages and to
        # self-employment and service business income, so judge the rate of pay
        # before it. Farm income and partnership earnings do not take part in
        # the response, so beside them it can move the rate of pay.
        usual_hours = amount_before_response(
            person,
            "weekly_hours_worked",
            "weekly_hours_worked_behavioural_response",
            year,
        )
        # Hours and pay are stored in 32 bits. Allow the most that this can
        # move them, so that pay at exactly the minimum wage passes: half a
        # storage step of the hours, at the minimum wage for the year, plus
        # half a step of each source of pay. Half a step is at most 1/2^24 of
        # an amount, and 168 hours a week at $7.25 pay 168 x 52 x $7.25 =
        # $63,336 a year. So for pay near the minimum, the allowance is at most
        # 2 x $63,336 / 2^24 = $0.0076, under a cent for any hours up to 168.
        allowance = half_storage_step(usual_hours) * weeks * gov.dol.minimum_wage
        annual_pay = 0
        has_loss = False
        for source in p.income.wage_sources + p.income.self_employment_sources:
            if source in PRE_RESPONSE_INPUTS:
                pay = amount_before_response(
                    person, source, f"{source}_behavioral_response", year
                )
            else:
                pay = person(source, year).astype(float)
            # A loss counts as no pay, so it does not reduce the pay from
            # other work. Hours are not split by source, so the hours spent
            # in the losing business still raise the minimum.
            has_loss = has_loss | (pay < 0)
            pay = max_(pay, 0)
            annual_pay = annual_pay + pay
            allowance = allowance + half_storage_step(pay)
        # Neither side is rounded: weekly hours can be a long decimal, as in
        # 160 hours a month, and rate x hours can have a fraction of a cent.
        minimum_pay = usual_hours * weeks * gov.dol.minimum_wage
        meets_wage_floor = annual_pay >= minimum_pay - allowance
        # In two groups a business loss still offsets the adult's other business
        # income, because the inputs do not settle the case. In the first, they
        # do not show who is in the household. In the second, an adult with a
        # loss works less than twice the required hours in all, so neither kind
        # of work need have the required hours.
        # la_ccap_minimum_wage_weekly_hours settles the second.
        required = spm_unit.project(required_hours)
        unclear_home = spm_unit.project(spm_unit.any(possible_spouse))
        unclear_hours = has_loss & (usual_hours < 2 * required)
        wages = add(person, year, p.income.wage_sources).astype(float)
        business = max_(add(person, year, p.income.self_employment_sources), 0)
        gap = wages + business - hours.astype(float) * weeks * gov.dol.minimum_wage
        meets_wage_floor = where(
            unclear_home | unclear_hours, np.round(gap, 2) >= 0, meets_wage_floor
        )
        estimated_hours = where(meets_wage_floor, hours, 0)
        countable_hours = where(verified_hours >= 0, verified_hours, estimated_hours)
        meets_work_requirement = countable_hours >= required
        meets = meets_work_requirement | student | disabled
        failing_adults = spm_unit.sum(is_head_or_spouse & ~meets)
        # §509.A.5.b waives the requirement for homeless parents.
        homeless = spm_unit.household("is_homeless", year)
        return (failing_adults == 0) | homeless
