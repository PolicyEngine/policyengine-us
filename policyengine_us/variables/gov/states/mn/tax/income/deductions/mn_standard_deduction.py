from policyengine_us.model_api import *


class mn_standard_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota standard deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # Through 2018: 26 U.S.C. 63(c), 2016 edition, and the 2018 Form M1
        # instructions, line 4, PDF pages 10-11
        "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleA-chap1-subchapB-partI-sec63.htm",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_18.pdf#page=10",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2024-02/m1-inst-22.pdf",
        "https://www.revisor.mn.gov/statutes/cite/290.0123",
        # 2026 Form M1 instructions: Standard Deduction Table and Worksheet
        # for Line 4 - Dependent Standard Deduction (page 13), Worksheets A
        # and B for Line 4 (page 14).
        # PDF pages 13-14
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1-inst-26_1.pdf#page=13",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # Through 2018 Minnesota took the federal standard deduction of
        # 26 U.S.C. 63(c) as of 2016. It does not fall with income.
        p = parameters(period).gov.states.mn.tax.income.deductions.standard
        filing_status = tax_unit("filing_status", period)
        base_amt = p.base[filing_status]
        extra_amt = tax_unit("aged_blind_count", period) * p.extra[filing_status]
        # Section 63(c)(5) limits only the basic amount of a filer whom
        # another taxpayer can claim. The aged and blind amounts come on top.
        earned_income = tax_unit("standard_deduction_worksheet_earned_income", period)
        dependent_limit = max_(
            p.dependent.amount,
            earned_income + p.dependent.additional_earned_income,
        )
        dependent_elsewhere = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        limited_base = where(
            dependent_elsewhere, min_(base_amt, dependent_limit), base_amt
        )
        return limited_base + extra_amt

    def formula_2019(tax_unit, period, parameters):
        # Calculate standard deduction base amount and any additional amount for aged/blind
        p = parameters(period).gov.states.mn.tax.income.deductions.standard
        filing_status = tax_unit("filing_status", period)
        lower_reduction_rate = p.reduction.excess_agi_fraction.low
        lower_reduction_threshold = p.reduction.agi_threshold.low[filing_status]
        agi = tax_unit("adjusted_gross_income", period)
        lower_excess = max_(0, agi - lower_reduction_threshold)
        base_amt = p.base[filing_status]
        aged_blind_count = tax_unit("aged_blind_count", period)
        extra_amt = aged_blind_count * p.extra[filing_status]
        unlimited_std_ded = base_amt + extra_amt
        # Minn. Stat. 290.0123, subd. 3: when another taxpayer can claim the
        # filer (or, on a joint return, either spouse) as a dependent, the
        # whole standard deduction, aged and blind amounts included, is
        # limited to the greater of a minimum amount or earned income plus
        # an additional amount, but not more than the subdivision 1,
        # clause (3) amount (the single base amount).
        dependent_elsewhere = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        earned_income = tax_unit("standard_deduction_worksheet_earned_income", period)
        dependent_limit = max_(
            p.dependent.amount,
            min_(
                earned_income + p.dependent.additional_earned_income,
                p.base.SINGLE,
            ),
        )
        std_ded = where(
            dependent_elsewhere,
            min_(unlimited_std_ded, dependent_limit),
            unlimited_std_ded,
        )
        alternate_reduction_amount = p.reduction.alternate.rate * std_ded
        if p.reduction.alternate_reduction_applies:
            higher_reduction_threshold = p.reduction.agi_threshold.high[filing_status]

            spread = higher_reduction_threshold - lower_reduction_threshold
            lower_reduction_amount = lower_reduction_rate * min_(lower_excess, spread)
            higher_reduction_rate = p.reduction.excess_agi_fraction.high
            higher_excess = max_(0, agi - higher_reduction_threshold)
            higher_reduction_amount = higher_reduction_rate * higher_excess
            main_reduction_amount = lower_reduction_amount + higher_reduction_amount
            alternate_reduction_applies = agi > p.reduction.alternate.income_threshold
            smaller_reduction_amount = min_(
                alternate_reduction_amount, main_reduction_amount
            )
            reduction = where(
                alternate_reduction_applies,
                alternate_reduction_amount,
                smaller_reduction_amount,
            )
        else:
            # ... calculate pre-limitation amount
            excess_agi = max_(0, agi - lower_reduction_threshold)
            main_reduction_amount = lower_reduction_rate * excess_agi
            reduction = min_(alternate_reduction_amount, main_reduction_amount)
        return max_(0, std_ded - reduction)
