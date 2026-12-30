from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    income_is_in_case,
)


def farm_and_partnership_profit(person, year):
    """Each person's yearly profit from farming and from working in a partnership.

    Each of the two counts with at least zero, and only in the case.
    """
    farm = max_(person("farm_operations_income", year), 0)
    share = person("partnership_income", year)
    passive = max_(person("passive_partnership_s_corp_income", year), 0)
    # Schedule K-1, box 14, for a partner whose share isn't entered.
    from_work = max_(person("partnership_self_employment_net_earnings", year), 0)
    profit = farm + where(share == 0, from_work, max_(share - passive, 0))
    if not np.any(profit > 0):
        return profit
    return where(income_is_in_case(person, year), profit, 0)
