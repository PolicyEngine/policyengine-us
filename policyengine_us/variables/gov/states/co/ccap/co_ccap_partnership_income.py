from policyengine_us.model_api import *


class co_ccap_partnership_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Colorado CCAP income from a person's own partnership"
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
        return max_(profit - max_(passive, 0), 0) / MONTHS_IN_YEAR
