from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


def is_clear_member(person, year):
    """Count income for minors, the head and the spouse in a clear case.

    Everyone else keeps the earlier result, including the whole household
    when a grown child could have been classified as the spouse.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return ((age < 18) | head | spouse) & ~home.any(possible_child)


class in_tanf_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana TANF gross income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-1-1.7",
        # PDF pages 6, 11
        "https://www.in.gov/fssa/dfr/files/2800.pdf#page=6",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        participating = person("in_tanf_is_participating_member", period)
        profit = farm_and_partnership_profit(person, period.this_year) / MONTHS_IN_YEAR
        if np.any(profit > 0):
            profit = where(is_clear_member(person, period.this_year), profit, 0)
        earned = person("tanf_gross_earned_income", period) + profit
        return spm_unit.sum(where(participating, earned, 0)) + spm_unit(
            "in_tanf_unearned_income", period
        )
