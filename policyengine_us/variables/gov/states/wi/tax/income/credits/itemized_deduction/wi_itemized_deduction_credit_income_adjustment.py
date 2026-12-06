from policyengine_us.model_api import *


class wi_itemized_deduction_credit_income_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Direct Schedule I income differences for Wisconsin's itemized deduction credit"
    )
    unit = USD
    documentation = (
        "Schedule I differences between federal adjusted gross income and the "
        "same amount under Wisconsin's Code that the model can measure: "
        "dependent care benefits excluded above Wisconsin's $5,000 ($2,500 "
        "for a separate return) exclusion, less business losses disallowed "
        "by section 461(l), which Wisconsin has not adopted."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # Wis. Stat. 71.01(6)(n): the Internal Revenue Code as amended to
        # December 31, 2022, for taxable years beginning after 2022.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/01/6/n",
        # Wisconsin Tax Bulletin 234, item 2: dependent care benefits.
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=2",
        # Schedule I instructions, difference 6: excess business losses.
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleI-Inst.pdf#page=6",
    )

    def formula(tax_unit, period, parameters):
        # The 2022 parameters hold the exclusion cap in Wisconsin's Code.
        cap = parameters(
            "2022-12-31"
        ).gov.irs.gross_income.dependent_care_assistance_programs.reduction_amount
        wi_cap = where(
            tax_unit("cdcc_treated_as_unmarried", period),
            cap["SINGLE"],
            cap[tax_unit("filing_status", period)],
        )
        exclusion = tax_unit("dependent_care_assistance_exclusion", period)
        return max_(exclusion - wi_cap, 0) - tax_unit("excess_business_loss", period)
