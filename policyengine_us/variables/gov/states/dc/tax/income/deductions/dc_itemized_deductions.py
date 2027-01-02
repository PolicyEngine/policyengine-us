from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.tax.income.deductions.dc_investment_interest_deduction import (
    dc_adjusted_itemized_amount,
    dc_federal_itemization,
    dc_investment_interest_adjustment,
)


def itemized_deductions_at_agi(tax_unit, period, parameters, dc_agi):
    """DC itemized deductions with the phase-out figured on dc_agi."""
    # Calculation F, lines a-f, removes federal SALT and adds real estate taxes.
    uncapped_property_taxes = add(tax_unit, period, ["real_estate_taxes"])
    investment_interest = tax_unit("dc_investment_interest_deduction", period)
    interest_adjustment = dc_investment_interest_adjustment(
        tax_unit, period, investment_interest
    )
    in_dc = tax_unit.household("state_code", period) == StateCode.DC
    interest_adjustment = where(in_dc, interest_adjustment, 0)
    itm_deds_less_salt = dc_adjusted_itemized_amount(
        tax_unit, period, "itemized_deductions_less_salt", interest_adjustment
    )
    dc_itm_deds = itm_deds_less_salt + uncapped_property_taxes
    limitation = parameters(period).gov.irs.deductions.itemized.limitation
    if limitation.applies and limitation.obbb.applies:
        federal_reduction = tax_unit(
            "itemized_taxable_income_deductions_reduction", period
        )
        if np.any(interest_adjustment != 0):
            # Section 68 also depends on the section 199A taxable income cap.
            federal_return = dc_federal_itemization(
                tax_unit, period, interest_adjustment
            )
            corrected_reduction = federal_return.calculate(
                "itemized_taxable_income_deductions_reduction", period
            )
            federal_reduction = where(
                interest_adjustment == 0, federal_reduction, corrected_reduction
            )
        dc_itm_deds = dc_itm_deds - federal_reduction
    dc_itm_deds = max_(0, dc_itm_deds)
    exempt_deds = investment_interest + add(
        tax_unit,
        period,
        [
            "medical_expense_deduction",
            "casualty_loss_deduction",
            # D.C. Code 47-1803.04(c)(2)(B)(ii)(III) includes section 165(d).
            "wagering_losses_deduction",
        ],
    )
    nonexempt_deds = max_(0, dc_itm_deds - exempt_deds)
    # Candidate: us-dc:additional-deductions-standard-deduction-filers
    # Section 47-1803.04(a)(1) includes the additional deductions, and
    # (c)(2)(B)(ii) exempts none of them. Keep them outside section 68.
    additional = tax_unit("dc_additional_deductions", period)
    nonexempt_deds += additional
    filing_status = tax_unit("filing_status", period)
    p = parameters(period).gov.states.dc.tax.income.deductions
    phase_out_start = p.itemized.phase_out.start[filing_status]
    excess_agi = max_(0, dc_agi - phase_out_start)
    phase_out_amount = excess_agi * p.itemized.phase_out.rate
    return dc_itm_deds + additional - min_(nonexempt_deds, phase_out_amount)


class dc_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "DC itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://code.dccouncil.gov/us/dc/council/laws/26-189#%C2%A77112(e)",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/52926_D-40_12.21.21_Final_Rev011122.pdf#page=18",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2022_D-40_Booklet_Final_blk_01_23_23_Ordc.pdf#page=17",
        # D.C. Code 47-1803.04(c)(1) and (c)(2)(B)(ii).
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.04",
        # 2025 D-40 booklet, Calculation F.
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_D40_Book_082026_v1.pdf#page=20",
    )
    defined_for = StateCode.DC

    def formula(tax_unit, period, parameters):
        dc_agi = add(tax_unit, period, ["dc_agi"])
        return itemized_deductions_at_agi(tax_unit, period, parameters, dc_agi)
