from policyengine_us.model_api import *


def itemized_deductions_at_agi(tax_unit, period, parameters, dc_agi):
    """DC itemized deductions with the phase-out figured on dc_agi."""
    # follows Calculation F in references
    # calculate US itemized deductions less state non-property taxes
    itm_deds_less_salt = tax_unit("itemized_deductions_less_salt", period)
    uncapped_property_taxes = add(tax_unit, period, ["real_estate_taxes"])
    # calculate DC itemized deductions before partial phase-out
    dc_itm_deds = itm_deds_less_salt + uncapped_property_taxes
    # Schedule A includes the Form 4952 deduction. Replace the raw
    # expense in the modeled subtotal before applying the DC phaseout.
    investment_interest_deduction = tax_unit.empty_array()
    if (
        "interest_deduction"
        in parameters(period).gov.irs.deductions.itemized_deductions
    ):
        investment_interest_expense = add(
            tax_unit, period, ["investment_interest_expense"]
        )
        investment_interest_deduction = tax_unit(
            "dc_investment_interest_deduction", period
        )
        dc_itm_deds += investment_interest_deduction - investment_interest_expense
    # apply partial phase-out of DC itemized deductions
    EXEMPT_ITEMS = [
        "medical_expense_deduction",
        "casualty_loss_deduction",
        # Losses described in section 165(d) of the Internal Revenue Code.
        "wagering_losses_deduction",
    ]
    exempt_deds = investment_interest_deduction + add(tax_unit, period, EXEMPT_ITEMS)
    # Section 47-1803.04(a)(1) includes subsection (e) in itemized
    # deductions, so subsection (c)(2) reduces them with the nonexempt pool.
    additional_deductions = tax_unit("dc_additional_deductions", period)
    nonexempt_deds = max_(0, dc_itm_deds - exempt_deds) + additional_deductions
    filing_status = tax_unit("filing_status", period)
    p = parameters(period).gov.states.dc.tax.income.deductions
    phase_out_start = p.itemized.phase_out.start[filing_status]
    excess_agi = max_(0, dc_agi - phase_out_start)
    phase_out_amount = excess_agi * p.itemized.phase_out.rate
    limited_nonexempt_deds = max_(0, nonexempt_deds - phase_out_amount)
    return exempt_deds + limited_nonexempt_deds


class dc_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "DC itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.04",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/52926_D-40_12.21.21_Final_Rev011122.pdf#page=18",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2022_D-40_Booklet_Final_blk_01_23_23_Ordc.pdf#page=17",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_D40_Book_082026_v1.pdf#page=20",
    )
    defined_for = StateCode.DC

    def formula(tax_unit, period, parameters):
        dc_agi = add(tax_unit, period, ["dc_agi"])
        return itemized_deductions_at_agi(tax_unit, period, parameters, dc_agi)
