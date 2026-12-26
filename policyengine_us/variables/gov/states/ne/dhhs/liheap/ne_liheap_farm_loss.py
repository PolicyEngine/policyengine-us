from policyengine_us.model_api import *


class ne_liheap_farm_loss(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP farm loss that offsets other income"
    documentation = (
        "Reported allowable losses, capped at each Schedule F loss, less "
        "any amount already used against equipment gains. Only farms with "
        "annual gross proceeds of at least $1,000 (assumed by default) can "
        "offset other self-employment income and then other countable income."
    )
    defined_for = StateCode.NE
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
        # 475 NAC 3-002.04(B)(iv), text in effect from July 28, 2026 (page 38).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=38",
        # 475 NAC 3-002.04(B)(i)(4), text in effect for FY2026 (pages 44-45).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=44",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        schedule_f_loss = max_(-person("farm_operations_income", period), 0)
        allowable = person("ne_liheap_allowable_farm_loss", period)
        # Attribute a shared gain to the filers in proportion to their farm
        # losses. A dependent does not share the filers' equipment gain.
        filer = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        filer_loss = schedule_f_loss * filer
        total = person.tax_unit.sum(filer_loss)
        gain = person.tax_unit("ne_liheap_equipment_gain", period)
        used = where(
            gain >= total, filer_loss, gain * filer_loss / where(total > 0, total, 1)
        )
        loss = max_(min_(allowable, schedule_f_loss) - used, 0)
        # A farm loss is unrelated to work-study pay (7 CFR 273.9(c)(3)).
        # Exclude qualifying pupils under (c)(7) and prorate excluded members.
        countable = ~person("snap_excluded_child_earner", period.first_month)
        share = person("ne_liheap_income_share", period)
        meets_threshold = person("ne_liheap_farm_meets_proceeds_threshold", period)
        return spm_unit.sum(loss * meets_threshold * countable * share)
