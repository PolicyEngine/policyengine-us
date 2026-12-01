from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions import (
    calculate_itemized_deduction_before_rounding,
)


class amt_income_before_separate_addition(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "AMT taxable income before the married filing separately addition"
    unit = USD
    documentation = (
        "Alternative minimum taxable income determined without the increase "
        "26 U.S.C. 55(d)(2) makes for a married individual filing a separate "
        "return, which is figured on this amount (Form 6251 line 4 before the "
        "additional amount)."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/55#d_2",
        "https://www.law.cornell.edu/uscode/text/26/56",
        # Form 6251 line 1 keeps a negative amount when taxable income is zero
        "https://www.irs.gov/pub/irs-prior/f6251--2024.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/f6251--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i6251--2025.pdf#page=2",
        # 2017 Form 6251 lines 6 and 7, and their instructions.
        "https://www.irs.gov/pub/irs-prior/f6251--2017.pdf#page=1",
        # PDF pages 2-3
        "https://www.irs.gov/pub/irs-prior/i6251--2017.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        irs = parameters(period).gov.irs
        p = irs.income.amt
        # Form 6251 line 1: Form 1040 line 15 if more than zero. If line 15
        # is zero, line 11 minus line 14, entered as a negative amount if
        # less than zero. Before 2018 the personal exemptions were not
        # subtracted, which taxable income plus exemptions also gives.
        taxable_income = tax_unit("taxable_income", period)
        exemptions = tax_unit("exemptions", period)
        agi = tax_unit("adjusted_gross_income", period)
        deductions = tax_unit("taxable_income_deductions", period)
        # From 2018 both branches equal agi - deductions; the taxable income
        # branch only differs before 2018, when exemptions were subtracted.
        line_1 = where(
            taxable_income > 0,
            taxable_income + exemptions,
            agi - deductions,
        )
        # 2025 line 1a: deductions in line 14 that are not taken for the AMT.
        deductions_add_back = (
            add(tax_unit, period, p.deductions_add_back) if p.deductions_add_back else 0
        )
        # 2025 line 2b (2017 line 7): refunds of state and local taxes in
        # income are not AMTI (26 U.S.C. 56(b)(1)(C), formerly (D)). Subtract
        # what irs_gross_income put in AGI: each head's or spouse's refund,
        # floored at zero. Dependents' refunds are on their own returns.
        person = tax_unit.members
        filer = ~person("is_tax_unit_dependent", period)
        tax_refunds = tax_unit.sum(
            filer * max_(0, person("salt_refund_income", period))
        )
        amt_excluded_deductions = tax_unit("amt_excluded_deductions", period)
        amt_income = (
            line_1 + deductions_add_back + amt_excluded_deductions - tax_refunds
        )

        # Section 68 does not apply to AMTI (26 U.S.C. 56(b)(1)(E), formerly
        # (F)). Use the full itemized deductions before taxable income rounds.
        itemizes = tax_unit("tax_unit_itemizes", period)
        limitation = irs.deductions.itemized.limitation
        itemized = "itemized_taxable_income_deductions"
        itemizer_deductions = (
            irs.deductions.deductions_if_itemizing
            if limitation.applies and limitation.obbb.applies
            else ()
        )
        reduction_name = "itemized_taxable_income_deductions_reduction"

        def reverse_reduction():
            # Reverse section 68 on supplied totals and under the historical
            # limitation (2017 Form 6251, line 6).
            reduction = where(itemizes, tax_unit(reduction_name, period), 0)
            return amt_income - reduction

        if itemized in itemizer_deductions and not any(
            has_input_for_period(tax_unit.simulation, variable, period)
            for variable in (
                "taxable_income_deductions",
                "taxable_income_deductions_if_itemizing",
                itemized,
            )
        ):
            other_deductions = [
                deduction for deduction in itemizer_deductions if deduction != itemized
            ]
            full_itemized = max_(
                0, tax_unit("total_itemized_taxable_income_deductions", period)
            )
            income_without_section_68 = (
                agi.astype(np.float64)
                - add(tax_unit, period, other_deductions)
                - full_itemized
            )
            amt_income_without_section_68 = (
                income_without_section_68
                + deductions_add_back
                + amt_excluded_deductions
                - tax_refunds
            )
            if not has_input_for_period(tax_unit.simulation, "taxable_income", period):
                return where(itemizes, amt_income_without_section_68, amt_income)

            reduction = calculate_itemized_deduction_before_rounding(
                tax_unit, period, parameters, reduction_name
            )
            # A supplied amount can match the calculated regular income once
            # stored as float32. Use the pre-limit deductions for that filer.
            regular_income = (
                income_without_section_68 - exemptions + min_(reduction, full_itemized)
            )
            matches_regular_income = (
                itemizes
                & (reduction > 0)
                & (taxable_income > 0)
                & (taxable_income == regular_income.astype(taxable_income.dtype))
            )
            return where(
                matches_regular_income,
                amt_income_without_section_68,
                reverse_reduction(),
            )

        return reverse_reduction()
