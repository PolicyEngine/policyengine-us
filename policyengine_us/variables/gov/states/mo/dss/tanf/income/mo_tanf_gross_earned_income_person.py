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


class mo_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Missouri TANF gross earned income for one earner"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Earnings with each source counted at no less than zero. Losses are "
        "added back to tanf_gross_earned_income, so when that total is entered "
        "directly, do not also enter a loss for the same person. Farm and "
        "partnership profit is not added to a positive entered total either."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-25/"
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        return max_(person("tanf_gross_earned_income", period), 0)

    # The list of earnings sources starts in July 2010.
    def formula_2010_07_01(person, period, parameters):
        # DSS Manual 0210.015.25: "In no case may the expenses of producing
        # income from a given source exceed income from that source."
        total = person("tanf_gross_earned_income", period)
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
        losses = np.zeros(person.count)
        for source in sources:
            losses += max_(-person(source, period), 0)
        profit = farm_and_partnership_profit(person, period.this_year) / MONTHS_IN_YEAR
        if np.any(profit > 0):
            # An entered total of the month's earnings already holds the profit.
            name = "tanf_gross_earned_income"
            entered = reported(person, name, period) & (total > 0)
            profit = where(
                is_clear_member(person, period.this_year) & ~entered, profit, 0
            )
        return max_(total + losses, 0) + profit
