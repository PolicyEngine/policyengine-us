from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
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


class nm_works_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "New Mexico Works nonexempt earned income (person)"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(person, period, parameters):
        profit = farm_and_partnership_profit(person, period.this_year)
        if np.any(profit):
            profit = where(is_clear_member(person, period.this_year), profit, 0)
        return person("tanf_gross_earned_income", period) + profit / MONTHS_IN_YEAR

    def formula_2007_11_15(person, period, parameters):
        p = parameters(period).gov.states.nm.hca.nm_works.income
        age = person("age_in_month", period)
        is_payee = person("nm_works_is_payee", period)
        exempt = (age < p.child_earned_income_exclusion_age) & ~is_payee
        profit = farm_and_partnership_profit(person, period.this_year)
        if np.any(profit):
            profit = where(is_clear_member(person, period.this_year), profit, 0)
        gross_earned = (
            person("tanf_gross_earned_income", period) + profit / MONTHS_IN_YEAR
        )
        paid_to_others = person("nm_works_child_earned_income_paid_to_others", period)
        countable_child_earnings = np.clip(paid_to_others, 0, max_(gross_earned, 0))
        return where(exempt, countable_child_earnings, gross_earned)
