from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income._income_counts import (
    income_counts,
)


class ca_tanf_farm_and_partnership_profit(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs profit from farming and from working in a partnership"
    documentation = (
        "CalWORKs counts farm profit and profit from working in a partnership "
        "as earnings for a parent whom every child at home names, for the named "
        "parent of a half-sibling, for a parent or a parent's spouse in a clear "
        "case and for a pregnant person without a child. A loss in one reduces "
        "the profit in the other."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=10",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=38",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
    )

    def formula(person, period, parameters):
        # MPP 44-113.212 takes the total profit from self-employment.
        profit = farm_and_partnership_profit(person, period)
        if not np.any(profit > 0):
            return profit
        return where(income_counts(person, period, parameters), profit, 0)
