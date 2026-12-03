from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility.is_ga_tanf_dependent_child import (
    age_in_month,
    dependent_child_role,
    in_high_school,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rental import (
    active_rental_income,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    drop_fractional_cents,
    sum_converted_income,
)


def exclude_student_earnings(
    person, period, parameters, earned, include_part_time=False
):
    age = age_in_month(person, period)
    p = parameters(period).gov.states.ga.dfcs.tanf.income
    school = in_high_school(person, period)
    full_time = person("is_full_time_student", period.this_year)
    student = (full_time & ((age < 18) | school)) | (include_part_time & school)
    excluded = (
        student & (age < p.student_age_limit) & dependent_child_role(person, period)
    )
    return where(excluded, 0, earned)


def converted_earnings(person, period, parameters):
    p = parameters(period).gov.hhs.tanf.cash.income.sources
    earned = person("tanf_gross_earned_income", period)
    if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
        return drop_fractional_cents(earned)
    return sum_converted_income(person, period, p.earned)


class ga_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28-.12",
        "https://rules.sos.ga.gov/gac/290-2-28-.13",
        "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=270",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_1997_07_01(person, period, parameters):
        earned = person("tanf_gross_earned_income", period)
        return exclude_student_earnings(person, period, parameters, earned)

    def formula_2023_05_01(person, period, parameters):
        earned = converted_earnings(person, period, parameters)
        return exclude_student_earnings(person, period, parameters, earned)

    def formula_2025_02_01(person, period, parameters):
        earned = converted_earnings(person, period, parameters)
        rental = drop_fractional_cents(active_rental_income(person, period, parameters))
        return exclude_student_earnings(
            person, period, parameters, earned + rental, True
        )
