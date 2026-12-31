from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
    unless_total_entered,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    full_time_student,
    in_k12_school,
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


def monthly_profit(person, period):
    """A month of the farm and partnership profit that counts.

    A person's entered monthly total of earnings already includes it.
    """
    year = period.this_year
    profit = farm_and_partnership_profit(person, year)
    if np.any(profit):
        profit = where(is_clear_member(person, year), profit, 0)
        total = "tanf_gross_earned_income"
        profit = unless_total_entered(person, total, period, profit)
    return profit / MONTHS_IN_YEAR


class nh_fanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire FANF gross earned income after the student exclusion"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-80.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    defined_for = StateCode.NH

    def formula(person, period, parameters):
        # Current RSA 167:80 IV(b) and He-W 654.04(a)(5). Earlier years were not checked.
        # K-12 attendance and full-time status default to true at ages 5-17, also
        # beside another home that enters them.
        in_school = in_k12_school(person, period) | person(
            "is_in_secondary_school", period.this_year
        )
        exclude = (
            person("nh_fanf_dependent_child", period)
            & full_time_student(person, period)
            & in_school
        )
        earned = person("tanf_gross_earned_income", period) + monthly_profit(
            person, period
        )
        return where(exclude, 0, earned)
