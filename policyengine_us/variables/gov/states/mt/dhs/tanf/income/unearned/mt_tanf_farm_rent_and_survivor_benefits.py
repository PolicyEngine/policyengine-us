from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)


class mt_tanf_farm_rent_and_survivor_benefits(Variable):
    value_type = float
    entity = Person
    label = "Montana TANF farm rent and survivors' benefits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.402",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=7",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=8",
    )

    def formula(person, period, parameters):
        # A farm rental loss cannot offset other income.
        rent = max_(person("farm_rent_income", period), 0)
        amount = rent + max_(person("survivor_benefits", period), 0)
        if not np.any(amount > 0):
            return amount
        return where(income_is_in_case(person, period), amount, 0)
