from policyengine_us.model_api import *


class wi_schedule_i_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin adjustments to federal adjusted gross income (Schedule I)"
    unit = USD
    documentation = (
        "Form 1 line 2: Schedule I differences between federal adjusted gross "
        "income and the same amount under the Internal Revenue Code Wisconsin "
        "adopts, for the differences the model can measure: dependent care "
        "benefits excluded above Wisconsin's $5,000 ($2,500 for a separate "
        "return) exclusion, less business losses disallowed by section "
        "461(l), which Wisconsin has not adopted."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # Wis. Stat. 71.01(6)(n): the Internal Revenue Code as amended to
        # December 31, 2022, for taxable years beginning after 2022.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/01/6/n",
        # Wisconsin Tax Bulletin 234, item 2: dependent care benefits.
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=2",
        # Form 1 line 2 is Schedule I line 3. PDF pages 13-14
        "https://www.revenue.wi.gov/TaxForms2026/2026-Form1-Inst.pdf#page=13",
        # Line 4 caution: Wisconsin's dependent care exclusion stays $5,000.
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleWI-2441-Inst.pdf#page=3",
        # Differences 9 (excess business losses) and 31 (dependent care
        # assistance exclusion). PDF pages 8, 11
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleI-Inst.pdf#page=8",
        # Excess business losses.
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleI-Inst.pdf#page=8",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleI-Inst.pdf#page=6",
    )

    def formula(tax_unit, period, parameters):
        # Federal exclusion above Wisconsin's IRC 129(a)(2)(A) cap.
        federal = tax_unit("dependent_care_assistance_exclusion", period)
        wi_exclusion = tax_unit("wi_dependent_care_assistance_exclusion", period)
        return federal - wi_exclusion - tax_unit("excess_business_loss", period)
