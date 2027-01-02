from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported as was_entered
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    age_in_month,
    is_dependent_child_in_case,
)


def _care_categories(person, period, parameters):
    limit = parameters(period).gov.states.ri.dhs.works.income.dependent_child_age_limit
    age = age_in_month(person, period)
    adult = (age >= limit.non_student) & person(
        "is_incapable_of_self_care", period.this_year
    )
    child = is_dependent_child_in_case(person, period, limit) & ~adult
    return child, adult


def _monthly_estimates(spm_unit, period, parameters):
    person = spm_unit.members
    year = period.this_year
    childcare = spm_unit("childcare_expenses", year)
    adult_care = person("care_expenses", year)
    child_months = adult_months = MONTHS_IN_YEAR
    expense = "ri_works_verified_dependent_care_expenses"
    reports = person.get_holder(expense).get_input_periods(
        person.simulation.branch_name
    )
    # Estimate this month only from the unreported balance. Subtract full
    # payments before caps or exclusions, even for a child outside the case.
    for month in reports:
        if (
            month.this_year != year
            or month == period
            or (month.start.year, month.start.month) < (2008, 10)
        ):
            continue
        child, adult = _care_categories(person, month, parameters)
        reported = person(expense, month)
        paid = max_(reported, 0)
        childcare = childcare - spm_unit.sum(child * paid)
        adult_care = adult_care - adult * paid
        # Childcare is a unit total. Each adult has a separate annual bill.
        child_months = child_months - spm_unit.any(child & (reported >= 0))
        adult_months = adult_months - (adult & (reported >= 0))
    return max_(childcare, 0) / child_months, max_(adult_care, 0) / adult_months


class ri_works_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island Works dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/5362.pdf#page=7",
        # PDF pages 108-109
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=108",
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13521_20261021084330680.pdf#page=109",
    )
    defined_for = StateCode.RI

    def formula(spm_unit, period, parameters):
        # Per 218-RICR-20-00-2.15.5(B)(2): Dependent care expenses deducted
        # up to $200/month for children under age 2
        # up to $175/month for children age 2 and older or an incapacitated
        # adult living in the home and receiving cash assistance
        p = parameters(period).gov.states.ri.dhs.works.income.dependent_care
        person = spm_unit.members

        is_dependent = person("is_tax_unit_dependent", period)
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("age_in_month", period)

        care_recipient = is_dependent | incapacitated_adult
        max_per_person = p.amount.calc(age)
        total_max_deduction = spm_unit.sum(max_per_person * care_recipient)

        childcare_expenses = spm_unit("childcare_expenses", period)
        adult_care_expenses = add(spm_unit, period, ["care_expenses"])

        return min_(childcare_expenses + adult_care_expenses, total_max_deduction)

    def formula_2008_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.works.income.dependent_care
        person = spm_unit.members
        child, adult = _care_categories(person, period, parameters)
        member = person("ri_works_assistance_unit_member", period)
        child_recipient = child & member
        adult_recipient = adult & member

        reported = person("ri_works_verified_dependent_care_expenses", period)
        has_reported_care = reported >= 0
        paid_care = max_(reported, 0)
        child_estimate, adult_estimate = _monthly_estimates(
            spm_unit, period, parameters
        )
        child_cap = p.amount.calc(age_in_month(person, period))
        itemized_child_care = spm_unit.sum(
            where(child_recipient, min_(paid_care, child_cap), 0)
        )
        # Without a child's yes, a bill larger than the named charges can
        # include care for a sibling whose share was left unanswered.
        sharing, year = "shares_childcare_bill", period.this_year
        answered = was_entered(person, sharing, year)
        yes = answered & person(sharing, year)
        charge = person("pre_subsidy_childcare_expenses", year)
        named = child & (yes | (charge > 0))
        unexplained = ~spm_unit.any(child & yes) & (
            spm_unit("childcare_expenses", year)
            > spm_unit.sum(where(named, max_(charge, 0), 0)) + 0.01
        )
        settled = spm_unit.any(answered) & spm_unit.any(named) & ~unexplained
        capped = child_recipient & where(spm_unit.project(settled), named, ~answered)
        # Annual unit totals lack recipient allocations. Use them only when
        # there is no itemized childcare for the month.
        childcare = where(
            spm_unit.any(child & has_reported_care),
            itemized_child_care,
            min_(child_estimate, spm_unit.sum(where(capped, child_cap, 0))),
        )
        adult_care = where(has_reported_care, paid_care, adult_estimate)
        return childcare + spm_unit.sum(
            where(adult_recipient, min_(adult_care, p.adult_amount), 0)
        )
