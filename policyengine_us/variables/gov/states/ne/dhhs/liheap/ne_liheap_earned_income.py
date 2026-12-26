from policyengine_us.model_api import *


class ne_liheap_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP gross countable earned income"
    defined_for = StateCode.NE
    reference = (
        "https://liheapch.acf.gov/docs/2026/state-plans/NE_Plan_2026.pdf#page=7",
        # 475 NAC 3-002.04(B)(i) (page 44) and 3-002.06 (pages 47-48).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=44",
        # 475 NAC 3-002.04(B), text in effect from July 28, 2026 (pages 37-38).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=37",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        countable = person("snap_countable_earner", period.first_month)
        share = person("ne_liheap_income_share", period)
        wages = max_(person("employment_income", period), 0)
        self_employment = spm_unit("ne_liheap_self_employment_income", period)
        # 7 CFR 273.11(a)(2)(ii)(A) takes a farm loss first from other
        # self-employment income. What is left of it comes off the household's
        # total in ne_liheap_gross_income, so it does not reduce the earned
        # income that gets the 20% disregard.
        farm_loss = spm_unit("ne_liheap_farm_loss", period)
        return spm_unit.sum(wages * countable * share) + max_(
            self_employment - farm_loss, 0
        )
