from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income._income_counts import (
    income_counts,
)


def farm_and_partnership_profit(person, year):
    """Each person's yearly profit from farming and from working in a partnership.

    A loss in one reduces the profit in the other. A total loss counts as zero.
    """
    farm = person("farm_operations_income", year)
    share = person("partnership_income", year)
    # The passive entry can hold S corporation income too, so it takes away
    # the partnership share at most.
    passive = person("passive_partnership_s_corp_income", year)
    working = np.clip(share - passive, min_(share, 0), max_(share, 0))
    # Schedule K-1, box 14, shows a partner's earnings from work if entered.
    from_work = person("partnership_self_employment_net_earnings", year)
    return max_(farm + where(from_work != 0, from_work, working), 0)


class ca_tanf_farm_and_partnership_profit(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs profit from farming and from working in a partnership"
    documentation = (
        "CalWORKs counts farm profit and profit from working in a partnership "
        "as earnings for a parent whom every child at home names, for the named "
        "parent of a half-sibling, for the one relative in the children's unit, "
        "for a parent or a parent's spouse in a clear case and for a pregnant "
        "person without a child. A loss in one reduces the profit in the other."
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
