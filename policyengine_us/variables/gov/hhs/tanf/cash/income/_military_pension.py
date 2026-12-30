from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)


def counted_military_pension(person, year):
    """Each person's yearly military retired pay and survivor annuities in the case."""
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
    return where(income_is_in_case(person, year), amount, 0)
