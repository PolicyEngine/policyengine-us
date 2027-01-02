from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.tax.income.deductions.dc_investment_interest_deduction import (
    dc_federal_itemization,
    dc_investment_interest_adjustment,
)


def dc_itemizes(tax_unit, period):
    """Whether the unit itemizes in DC, with only allowable investment interest."""
    # DC follows the federal deduction election on D-40 line 17.
    simulation = tax_unit.simulation
    if has_input_for_period(simulation, "tax_unit_itemizes", period):
        itemizes = tax_unit("tax_unit_itemizes", period)
    else:
        investment_interest = tax_unit("dc_investment_interest_deduction", period)
        interest_adjustment = dc_investment_interest_adjustment(
            tax_unit, period, investment_interest
        )
        in_dc = tax_unit.household("state_code", period) == StateCode.DC
        interest_adjustment = where(in_dc, interest_adjustment, 0)
        if np.any(interest_adjustment != 0):
            federal_return = dc_federal_itemization(
                tax_unit, period, interest_adjustment
            )
            itemizes = federal_return.calculate("tax_unit_itemizes", period)
        else:
            itemizes = tax_unit("tax_unit_itemizes", period)
    return itemizes


class dc_deduction_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = "DC deduction for each tax unit"
    documentation = (
        "DC follows a supplied federal deduction election. When inferring the "
        "election, a supplied total_itemized_taxable_income_deductions is "
        "assumed to be before section 68. "
        "Entered totals and subtotals include the interest_deduction unless "
        "they fall below interest plus charitable_deduction (plus entered "
        "salt_deduction for totals only) by more than the rounding margin. "
        "The margin is the larger of $5 and four float32 steps, capped at "
        "half the disallowed interest. For ambiguous entries, enter the "
        "allowed interest_deduction or leave the total or subtotal blank."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DC

    reference = (
        "https://code.dccouncil.gov/us/dc/council/laws/26-189#%C2%A77112(e)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1803.04#(b)",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_D40_Book_082026_v1.pdf#page=20",
    )

    def formula(tax_unit, period, parameters):
        # Candidate: us-dc:additional-deductions-standard-deduction-filers
        # Section 47-1803.04(e) applies to any individual. Itemizers
        # already receive these deductions inside the phaseout.
        return where(
            dc_itemizes(tax_unit, period),
            tax_unit("dc_itemized_deductions", period),
            add(
                tax_unit, period, ["dc_standard_deduction", "dc_additional_deductions"]
            ),
        )
