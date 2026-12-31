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
    """Count income for the head and the spouse in a clear case.

    Everyone else keeps the earlier result, such as a pupil, whose earnings
    are disregarded, and the whole household when a grown child could have
    been classified as the spouse.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return (head | spouse) & ~home.any(possible_child)


def counted_profit(person, period):
    """The month's profit, unless the person's total earnings are entered."""
    profit = farm_and_partnership_profit(person, period.this_year) / MONTHS_IN_YEAR
    if not np.any(profit > 0):
        return profit
    entered = reported(person, "tanf_gross_earned_income", period)
    return where(is_clear_member(person, period.this_year) & ~entered, profit, 0)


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
        earned = person("tanf_gross_earned_income", period) + counted_profit(
            person, period
        )
        return spm_unit.sum(where(participating, earned, 0)) + spm_unit(
            "in_tanf_unearned_income", period
        )
