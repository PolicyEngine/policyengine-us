from policyengine_us.model_api import *


class de_income_tax_before_refundable_credits_separate(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Delaware income tax before refundable credits on the combined separate path"
    )
    unit = USD
    definition_period = YEAR
    # Section 1117(b): EITC belongs to the spouse with greater remaining tax.
    reference = (
        "https://delcode.delaware.gov/title30/c011/sc02/index.html#1117",
        "https://revenuefiles.delaware.gov/2025/PITForms_Instructions/PIT-RSS_2025-01_PaperInteractiveIPM.pdf#page=1",
    )
    defined_for = StateCode.DE

    def formula(tax_unit, period, parameters):
        _, remaining_tax = de_combined_separate_eitc_and_tax(tax_unit, period)
        return remaining_tax


def de_combined_separate_eitc_and_tax(tax_unit, period):
    """Return the applied nonrefundable EITC and the remaining Status 4 tax."""
    members = tax_unit.members
    is_head = members("is_tax_unit_head", period)
    is_spouse = members("is_tax_unit_spouse", period)

    line33 = members("de_income_tax_after_non_refundable_credits_indv", period)
    head_line33 = tax_unit.sum(is_head * line33)
    spouse_line33 = tax_unit.sum(is_spouse * line33)
    higher_tax = max_(head_line33, spouse_line33)
    lower_tax = min_(head_line33, spouse_line33)

    # PIT-RSS lines 12 and 17 cap the credit at the higher Line 33 balance.
    potential_eitc = tax_unit("de_non_refundable_eitc_potential", period)
    applied_eitc = min_(potential_eitc, higher_tax)
    remaining_tax = max_(higher_tax - applied_eitc, 0) + max_(lower_tax, 0)
    return applied_eitc, remaining_tax
