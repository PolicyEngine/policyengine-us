from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    full_time_student,
    has_entry,
    in_k12_school,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    _whole_monthly_dollars,
    whole_dollar_income,
)


def is_clear_member(person, year):
    """Count profit for minors, the head and spouse when membership is clear.

    Everyone else keeps the earlier result.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    # A grown child on the return can be mistaken for the head's spouse.
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    maybe_grown_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    member = (age < 18) | head | spouse
    return member & ~home.any(maybe_grown_child)


class hi_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF gross earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        # HAR 17-676-2, 17-676-50 and 17-676-80(1), PDF pages 6-7, 31, 57-58
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=6",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=19",
    )
    defined_for = StateCode.HI
    documentation = (
        "Leaves out the earnings of a child who studies full time, or part time "
        "while not employed full time. At 18, secondary enrollment counts as "
        "full time unless marked part time. A parent who heads the unit isn't a child."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.eligibility
        year = period.this_year
        age = person("age_in_month", period)
        part_time_college = person("is_part_time_college_student", year)
        part_time = part_time_college | person(
            "hi_tanf_part_time_secondary_student", year
        )
        full_time = full_time_student(person, period) & ~part_time
        secondary = person("is_in_secondary_school", year)
        in_school = in_k12_school(person, period) | secondary | part_time
        minor = (age < 18) & ~person("hi_tanf_independent_minor_parent", period)
        dependent_at_18 = (
            (age >= 18) & (age < 19) & person("hi_tanf_lives_with_relative", period)
        )
        # At 18 the child test already requires full-time secondary study.
        full_time_at_18 = dependent_at_18 & person("hi_tanf_child_eligible", period)
        student = (minor & (full_time | in_school)) | (dependent_at_18 & secondary)
        works_full_time = (
            person("weekly_hours_worked_before_lsr", year) >= p.full_time_weekly_hours
        ) | (person("monthly_hours_worked", year) >= p.full_time_monthly_hours)
        exempt = full_time_at_18 | (student & (full_time | ~works_full_time))
        counted = person("hi_tanf_unit_member", period) | person(
            "hi_tanf_deeming_spouse", period
        )
        earned = whole_dollar_income(person, period, parameters, "earned")
        profit = farm_and_partnership_profit(person, year)
        if np.any(profit):
            # An entered total of the month's earnings already holds the profit.
            name = "tanf_gross_earned_income"
            entered = has_entry(person, name, period) & (person(name, period) > 0)
            profit = where(is_clear_member(person, year) & ~entered, profit, 0)
        earned += _whole_monthly_dollars(profit.astype(np.float64) / MONTHS_IN_YEAR)
        return where(counted & ~exempt, earned, 0)
