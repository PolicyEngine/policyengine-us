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
    """Count only minors, the head and the spouse. Others keep the earlier result.

    If the spouse could be a grown child, the whole home keeps the earlier result.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return ((age < 18) | head | spouse) & ~home.any(possible_child)


class ny_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New York TANF gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.17",
    )

    def formula(person, period, parameters):
        exempt = person("ny_tanf_earned_income_exempt", period)
        # 18 NYCRR 352.17(a): profit from "a business enterprise or farming".
        year = period.this_year
        total = person("tanf_gross_earned_income", period)
        profit = farm_and_partnership_profit(person, year)
        if np.any(profit > 0):
            # An entered total of the month's earnings already holds the profit.
            entered = reported(person, "tanf_gross_earned_income", period) & (total > 0)
            profit = where(is_clear_member(person, year) & ~entered, profit, 0)
        return where(exempt, 0, total + profit / MONTHS_IN_YEAR)
