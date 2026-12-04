from policyengine_us.model_api import *


class or_non_itemizer_charitable_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon subtraction for charitable contributions by nonitemizers"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The federal deduction for charitable contributions by nonitemizers "
        "(26 U.S.C. 170(p)) that a full-year resident who takes the Oregon "
        "standard deduction subtracts on Schedule OR-ASC, Section B "
        "(subtraction code 393)."
    )
    reference = (
        # ORS 316.048 and 316.695(1)(c)(A).
        "https://www.oregonlegislature.gov/bills_laws/ors/ors316.html",
        # 2026 Publication OR-17. PDF pages 78, 105
        "https://secure.dor.state.or.us/Services/draftforms/api/document/8058/download#page=78",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        # Subtraction code 393 is the amount claimed on the federal return, so
        # a federal itemizer has none.
        federal_deduction = tax_unit("charitable_deduction_for_non_itemizers", period)
        claimed_federally = ~tax_unit("tax_unit_itemizes", period)
        # A filer who itemizes on Schedule OR-A cannot take the subtraction.
        # ORS 316.695(1)(c)(A) subtracts the larger of the itemized and
        # standard deductions, and Publication OR-17 ("Oregon standard
        # deduction") allows the standard deduction only when it is the larger.
        standard_deduction = tax_unit("or_standard_deduction", period)
        itemized_deductions = tax_unit("or_itemized_deductions", period)
        takes_standard_deduction = standard_deduction > itemized_deductions
        return where(claimed_federally & takes_standard_deduction, federal_deduction, 0)
