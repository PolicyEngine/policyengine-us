from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def counted_military_pension(person, period):
    """Each person's yearly military retired pay and survivor annuities in the case.

    They are 0 in a month with an entered `tanf_gross_unearned_income` of the
    person, because that is already the whole unearned income.
    """
    year = period.this_year
    total = person("military_retirement_income", year)
    parts = add(
        person,
        year,
        ["military_retirement_pay", "military_retirement_pay_survivors"],
    )
    # An entered total makes everybody else's total read zero
    # (PolicyEngine/policyengine-core#810).
    amount = max_(where(total == 0, parts, total), 0)
    if not np.any(amount > 0):
        return amount
    entered = reported(person, "tanf_gross_unearned_income", period)
    return where(income_is_in_case(person, period) & ~entered, amount, 0)
