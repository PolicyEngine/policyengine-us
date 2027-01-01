from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


def is_clear_member(person, year):
    """Include minors, the head and the spouse unless the spouse could be a grown child.

    Everyone else keeps the earlier result, as does the whole home when
    the spouse's role is uncertain.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    # The return can identify a grown child as the head's spouse.
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return ((age < 18) | head | spouse) & ~home.any(possible_child)


class me_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF gross earned income"
    unit = USD
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. III, Section B(1)(a), and Ch. IV, Section D(2)
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=6",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=108",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        # "net profit from activities in which the individual is engaged as
        # self-employment"
        profit = farm_and_partnership_profit(person, period.this_year)
        if np.any(profit > 0):
            profit = where(is_clear_member(person, period.this_year), profit, 0)
        return person("tanf_gross_earned_income", period) + profit / MONTHS_IN_YEAR
