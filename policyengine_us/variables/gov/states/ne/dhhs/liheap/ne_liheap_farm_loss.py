from policyengine_us.model_api import *


class ne_liheap_farm_loss(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP farm loss that offsets other income"
    documentation = (
        "The household's losses from farming, as a positive amount. Nebraska "
        "offsets a farm loss against other countable income when a tax return "
        "shows it and the farm's gross proceeds are $1,000 or more a year. "
        "farm_operations_income is the Schedule F amount on the tax return. The "
        "proceeds test defaults to true unless reported otherwise. A Schedule F "
        "loss can include depreciation, which the rule does not allow as a "
        "cost, so the offset can be too large."
    )
    defined_for = StateCode.NE
    reference = (
        # 475 NAC 3-002.04(B)(iv), text in effect from July 28, 2026 (page 38).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=38",
        # 475 NAC 3-002.04(B)(i)(4), text in effect for FY2026 (pages 44-45).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=44",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        loss = max_(-person("farm_operations_income", period), 0)
        # A loss follows the member's other farm income: a student under 18's
        # is left out, and an excluded member's is prorated.
        countable = person("snap_countable_earner", period.first_month)
        share = person("ne_liheap_income_share", period)
        meets_threshold = person("ne_liheap_farm_meets_proceeds_threshold", period)
        return spm_unit.sum(loss * meets_threshold * countable * share)
