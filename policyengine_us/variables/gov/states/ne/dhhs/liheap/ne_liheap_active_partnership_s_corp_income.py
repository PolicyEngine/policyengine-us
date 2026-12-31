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
        # A partnership loss does not reduce S corporation profit, or the
        # reverse. Each input is one total per kind and does not show the
        # single businesses in it. A passive loss reduces neither. FY2026 475 NAC
        # 3-002.04(B)(i), p. 44, says "for each source of self-employment".
        # The July 28, 2026 text drops that phrase. 7 CFR 273.11(a)(2)(i)
        # could allow netting, but the farm-only offset in (a)(2)(ii)
        # and 475 NAC 3-002.04(B)(iv), p. 38, supports separate treatment.
        partnership = max_(person("partnership_income", period), 0)
        s_corp = max_(person("s_corp_income", period), 0)
        total = partnership + s_corp
        # The passive part is a subset of the total and is counted as unearned
        # income instead, so it gets no earned income disregard.
        passive = max_(person("passive_partnership_s_corp_income", period), 0)
        return max_(total - passive, 0)
