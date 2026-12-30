from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.medically_needy.income.ny_medicaid_excess_income_earnings import (
    current_earnings,
)


class ny_medicaid_excess_income_countable_earnings(Variable):
    value_type = float
    entity = Person
    label = "New York family Medicaid earnings after work and student deductions, before dependent care"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        # PDF pages 103,110-112
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=103",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid.medically_needy.income
        limit = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories.child.age_limit.NY
        year = period.this_year
        earned = current_earnings(person, period)
        student = person("is_full_time_student", year)
        attends = student | person("is_part_time_college_student", year)
        full_time = person("ny_medicaid_excess_income_works_full_time", period)
        # Count months with actual full-time earnings, including this month.
        months = np.zeros(person.count, dtype=int)
        for month in year.get_subperiods(MONTH)[: period.start.month]:
            months = months + (
                person("ny_medicaid_excess_income_works_full_time", month)
                & (current_earnings(person, month) > 0)
            )
        exempt = (person("age_in_month", period) < limit) & (
            (attends & ~full_time) | (student & (months <= p.student_months))
        )
        after_work = max_(earned - p.work_expense, 0)
        transition = person("ny_medicaid_excess_income_transition_month", period)
        fixed = (transition > 0) & (
            transition <= p.transitional_fraction_months + p.transitional_fixed_months
        )
        fraction = fixed & (transition <= p.transitional_fraction_months)
        after_fixed = max_(after_work - fixed * p.transitional_amount, 0)
        return where(
            exempt,
            0,
            after_fixed
            - where(fraction, after_fixed / p.transitional_fraction_denominator, 0),
        )
