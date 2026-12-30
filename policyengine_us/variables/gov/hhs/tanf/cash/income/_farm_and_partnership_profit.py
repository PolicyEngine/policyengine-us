from policyengine_us.model_api import *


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
