from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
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
        # K-12 attendance and full-time status default to true at ages 5-17.
        year = period.this_year
        in_school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        exclude = (
            person("nh_fanf_dependent_child", period)
            & person("is_full_time_student", year)
            & in_school
        )
        profit = farm_and_partnership_profit(person, year)
        if np.any(profit):
            name = "tanf_gross_earned_income"
            entered = reported(person, name, period) & (person(name, period) > 0)
            profit = where(is_clear_member(person, year) & ~entered, profit, 0)
        earned = person("tanf_gross_earned_income", period) + profit / MONTHS_IN_YEAR
        return where(exclude, 0, earned)
