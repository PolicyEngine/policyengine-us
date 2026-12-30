from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income._named_parent import (
    parent_of_every_child_at_home,
)


class ca_tanf_farm_and_partnership_profit(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs profit from farming and from working in a partnership"
    documentation = (
        "CalWORKs counts farm profit and profit from working in a partnership "
        "as earnings for a parent or a parent's spouse in a clear case. "
        "It also counts this profit for a parent named by every child at home."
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
        # MPP 44-113.212: a loss counts as zero.
        # Compute profit before the shared function filters ambiguous homes.
        farm = max_(person("farm_operations_income", period), 0)
        share = person("partnership_income", period)
        passive = max_(person("passive_partnership_s_corp_income", period), 0)
        from_work = max_(person("partnership_self_employment_net_earnings", period), 0)
        profit = farm + where(share == 0, from_work, max_(share - passive, 0))
        if not np.any(profit > 0):
            return profit
        in_case = farm_and_partnership_profit(person, period)
        parent = person("ca_tanf_parent_or_spouse", period)
        counted = where(parent, in_case, 0)
        named = parent_of_every_child_at_home(person, period)
        return where(named, profit, counted)
