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
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        countable = person("snap_countable_earner", period.first_month)
        share = person("ne_liheap_income_share", period)
        # 475 NAC 3-002.04(B)(i), in the text in effect for FY2026 (the current
        # text renumbers it), counts each source of self-employment, so the
        # existing net business and farm inputs are read, each floored at zero,
        # without another business expense deduction. The farm-loss offset needs
        # each farm's loss without depreciation and at least $1,000 of gross
        # proceeds, and an equipment gain needs the business it belongs to. The
        # inputs give neither, so both are left out (issue 13304), as is
        # Nebraska's tax-return/49%-ledger distinction.
        p = parameters(period).gov.states.ne.dhhs.liheap
        earned = 0
        for source in p.earned_income_sources:
            earned = earned + max_(person(source, period), 0)
        return spm_unit.sum(earned * countable * share)
