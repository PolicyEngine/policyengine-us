from policyengine_us.model_api import *


class ne_liheap_active_partnership_s_corp_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP active partnership and S corporation income"
    defined_for = StateCode.NE
    # 475 NAC 3-002.02(A)(ii), income from self-employment
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=28"

    def formula(person, period, parameters):
        # 475 NAC 3-002.04(B) counts each self-employment source separately.
        partnership = max_(person("partnership_income", period), 0)
        s_corp = max_(person("s_corp_income", period), 0)
        total = partnership + s_corp
        # The passive part is a subset of the total and is counted as unearned
        # income instead, so it gets no earned income disregard.
        passive = max_(person("passive_partnership_s_corp_income", period), 0)
        return max_(total - passive, 0)
