from policyengine_us.model_api import *


def ga_itemized_deductions(tax_unit, period, parameters):
    """Georgia itemized deductions: federal itemized deductions less the
    section 164 excess (from 2024) and the Georgia adjustment, floored at
    zero. Contributed reforms that redefine ga_deductions call this too."""
    p = parameters(period).gov.states.ga.tax.income.deductions.itemized.salt_cap
    itemized = tax_unit("itemized_taxable_income_deductions", period)
    if p.in_effect:
        # From 2024, O.C.G.A. § 48-7-27(b)(3) adds back the section 164
        # deduction above $10,000 ($5,000 married filing separately). It
        # replaced the add-back of income taxes paid to other jurisdictions.
        # The 2026 IT-511 (Lines 12a-c) still has itemizers remove
        # other-state income taxes as well. Statute over form: the model
        # removes only the section 164 excess.
        filing_status = tax_unit("filing_status", period)
        salt = tax_unit("salt_deduction", period)
        itemized = itemized - max_(0, salt - p.amount[filing_status])
    itemized = itemized - tax_unit("ga_itemized_deductions_adjustment", period)
    return max_(itemized, 0)


class ga_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia deductions"
    unit = USD
    reference = (
        # O.C.G.A. § 48-7-27(a)(1), as amended by HB 1437 (2022) Section 2-3,
        # ties itemization to the federal choice.
        "https://www.legis.ga.gov/api/legislation/document/20212022/212122#page=7",
        # O.C.G.A. § 48-7-27(b)(3), as amended by HB 1437 (2022) Section 2-4,
        # from 2024.
        "https://www.legis.ga.gov/api/legislation/document/20212022/212122#page=9",
        # Page 12 states:
        # "If you use the standard deduction on your Federal
        #  return, you must use the Georgia standard deduction on
        #  your Georgia return."
        # Page 13 states:
        # "If you itemize deductions on your Federal return, or if you
        #  are married filing separate and your spouse itemizes deductions,
        #  you must itemize deductions on your Georgia return."
        "https://dor.georgia.gov/document/document/2022-it-511-individual-income-tax-booklet/download",
        # 2026 IT-511, Lines 11 and 12a-c.
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=17",
    )
    definition_period = YEAR
    defined_for = StateCode.GA

    def formula(tax_unit, period, parameters):
        itemizes = tax_unit("tax_unit_itemizes", period)
        sd = tax_unit("ga_standard_deduction", period)
        itemized = ga_itemized_deductions(tax_unit, period, parameters)
        return where(itemizes, itemized, sd)
