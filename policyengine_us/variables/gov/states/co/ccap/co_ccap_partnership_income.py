from policyengine_us.model_api import *


class co_ccap_partnership_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Colorado CCAP partnership profit beyond net earnings from self-employment"
    documentation = (
        "Profit from a person's own partnership, less the passive part and less "
        "partnership_self_employment_net_earnings, which countable income adds "
        "as an entry of its own."
    )
    unit = USD
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=23",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=47",
    )

    def formula_2023_08_14(person, period, parameters):
        # Section 3.105.1(I)(2), now 3.111(I)(2): income from one's own
        # partnership less expenses. Schedule E already deducts the expenses.
        # The passive subset can include S corporations. Count only the
        # partnership profit left even if all that subset is partnership
        # income. Leave losses and ambiguous passive amounts out as before.
        year = period.this_year
        profit = person("partnership_income", year)
        passive = person("passive_partnership_s_corp_income", year)
        own_profit = max_(profit - max_(passive, 0), 0)
        # Net earnings from self-employment (Schedule K-1 box 14) are part of
        # this profit, and the income list counts them as an entry of their
        # own. Leave them out here, so that the two entries add up to the
        # profit, or to box 14 if that is more. Without a profit here, box 14
        # counts alone, a loss included.
        listed = person("partnership_self_employment_net_earnings", year)
        rest = where(own_profit > 0, max_(own_profit - listed, 0), 0)
        return rest / MONTHS_IN_YEAR
