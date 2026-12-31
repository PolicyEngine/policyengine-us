from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.earned.me_tanf_gross_earned_income import (
    is_clear_member,
)


class me_tanf_farm_rent_and_disability_pay(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF farm rent and disability pay"
    unit = USD
    definition_period = YEAR
    # 10-144 C.M.R. Ch. 331, Ch. III, Section B(1)(b)
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=6",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        # A loss lowers no other income.
        rent = max_(person("farm_rent_income", period), 0)
        amount = rent + max_(person("disability_benefits", period), 0)
        if not np.any(amount > 0):
            return amount
        in_case = income_is_in_case(person, period) & is_clear_member(person, period)
        return where(in_case, amount, 0)
