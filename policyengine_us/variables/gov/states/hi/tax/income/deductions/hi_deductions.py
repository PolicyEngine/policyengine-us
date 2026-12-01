from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    non_itemizer_charitable_deduction,
)


class hi_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Hawaii deductions"
    unit = USD
    reference = (
        "https://data.capitol.hawaii.gov/sessions/session2026/bills/HB2329_CD1_.pdf#page=1",
        # PDF pages 2-3: section 170 conformity from tax year 2026.
        "https://files.hawaii.gov/tax/news/announce/ann26-06.pdf#page=2",
        "https://files.hawaii.gov/tax/forms/2021/n11ins.pdf#page=20",
        "https://files.hawaii.gov/tax/legal/hrs/hrs_235.pdf#page=11",
        # PDF pages 15 (itemized deduction), 20 (standard deduction)
        "https://files.hawaii.gov/tax/forms/2022/n11ins.pdf#page=15",
        # PDF pages 15, 17-18 (Hawaii AGI limit), 20
        "https://files.hawaii.gov/tax/forms/2025/n11ins.pdf#page=15",
    )
    definition_period = YEAR
    defined_for = StateCode.HI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.hi.tax.income.deductions.itemized

        standard_deduction = tax_unit("hi_standard_deduction", period)
        total_itemized_deduction = tax_unit("hi_itemized_deductions", period)
        filing_status = tax_unit("filing_status", period)

        # check itemized deduction eligibility
        filing_status_eligible = (
            total_itemized_deduction > p.threshold.deductions[filing_status]
        )
        # HRS 235-2.4(a)(3) applies IRC 63(c)(5): the standard deduction of a
        # filer who can be claimed as a dependent is the greater of $500 or
        # earned income, up to the regular amount. As federally, a joint
        # return is limited when either spouse can be claimed.
        is_dependent_on_another_return = tax_unit(
            "head_or_spouse_is_dependent_elsewhere", period
        )
        # Worksheet earned income: federal Form 1040 line 1 wages and Schedule
        # 1 lines 3 (business) and 6 (farming), minus line 15 (N-11
        # instructions, PDF page 20).
        worksheet_earned_income = tax_unit(
            "standard_deduction_worksheet_earned_income", period
        )
        dependent_standard_deduction = min_(
            max_(p.threshold.dependent, worksheet_earned_income), standard_deduction
        )
        applicable_standard_deduction = where(
            is_dependent_on_another_return,
            dependent_standard_deduction,
            standard_deduction,
        )
        dependent_eligible = is_dependent_on_another_return & (
            total_itemized_deduction > dependent_standard_deduction
        )
        itemized_deductions_eligible = filing_status_eligible | dependent_eligible
        itemized_deduction = where(
            itemized_deductions_eligible, total_itemized_deduction, 0
        )
        charitable_deduction = non_itemizer_charitable_deduction(
            tax_unit, period, parameters, "hi_agi"
        )
        tip_income_deduction = tax_unit("hi_tip_income_deduction", period)
        return (
            max_(
                itemized_deduction,
                applicable_standard_deduction + charitable_deduction,
            )
            + tip_income_deduction
        )
