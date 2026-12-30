from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_line_5a import sales_tax_elected
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    charitable_deduction_eligible_members,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions import (
    itemized_amounts,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions_allowed_share import (
    section_68_allowed_share,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions_reduction import (
    itemized_input_mask,
    section_68_reduction_given_itemized_deductions,
)


class or_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "OR itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors316.html",  # 316.695 (1)(d)
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-a_101-007_2025.pdf#page=1",  # Lines 5 to 9
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm",
        # ORS 316.821 and the line 5 note: no income tax after a sales tax election.
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-a-inst_101-007-1_2025.pdf#page=3",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        # A filer who deducts sales tax on the federal return enters zero on
        # Schedule OR-A line 5. For an unreported election, the federal
        # amount identifies sales tax only when it matches sales tax alone.
        local_income_tax = tax_unit("local_income_tax", period)
        income_tax = tax_unit("state_withheld_income_tax", period) + local_income_tax
        sales_tax = tax_unit("state_and_local_sales_tax", period)
        federal_amount = tax_unit("state_and_local_sales_or_income_tax", period)
        deducts_sales_tax = sales_tax_elected(
            tax_unit,
            period,
            (federal_amount == sales_tax) & (federal_amount != income_tax),
        )
        # Schedule OR-A excludes Oregon income tax and caps local income taxes
        # (line 5), real estate taxes (line 6) and personal property taxes
        # (line 7) together on line 9.
        property_taxes = add(
            tax_unit,
            period,
            ["capped_property_taxes", "personal_property_tax_deduction"],
        )
        eligible_taxes = property_taxes + where(deducts_sales_tax, 0, local_income_tax)
        allowed_taxes = min_(eligible_taxes, tax_unit("salt_cap", period))
        subtotal = tax_unit("itemized_deductions_less_salt", period)
        entered_subtotal = itemized_input_mask(
            tax_unit, period, "itemized_deductions_less_salt"
        )
        components = parameters(period).gov.irs.deductions.itemized_deductions
        if entered_subtotal.any() and not entered_subtotal.all():
            non_salt = [d for d in components if d != "salt_deduction"]
            subtotal = where(
                entered_subtotal, subtotal, add(tax_unit, period, non_salt)
            )
        deductions = subtotal + allowed_taxes
        # Only the filers can deduct their own gifts. Apply the federal ceilings
        # and floor to their gifts, rather than all tax-unit members' gifts.
        positive_agi = tax_unit("positive_agi", period)
        all_gifts = charitable_deduction_given_contribution_base(
            tax_unit, period, parameters, positive_agi
        )
        filer_gifts = charitable_deduction_given_contribution_base(
            tax_unit,
            period,
            parameters,
            positive_agi,
            eligible_members=charitable_deduction_eligible_members(
                tax_unit, period, require_eligible_head=True
            ),
        )
        allowed_share = tax_unit(
            "itemized_taxable_income_deductions_allowed_share", period
        )
        # Correct only a subtotal built from the computed whole-unit gifts,
        # not a deduction, subtotal or share supplied as an input. Checking
        # for inputs, rather than for stored computed values, keeps the result
        # independent of request order and of which values a simulation drops.
        # A reform that drops or neutralizes the federal charitable deduction
        # leaves no gifts in the subtotal to correct.
        gift_correction = 0
        if "charitable_deduction" in components:
            gifts = tax_unit("charitable_deduction", period)
            entered_gifts = itemized_input_mask(
                tax_unit, period, "charitable_deduction"
            )
            correct = (
                ~entered_subtotal
                & ~entered_gifts
                & (gifts == all_gifts.astype(gifts.dtype))
            )
            gift_correction = where(correct, all_gifts - filer_gifts, 0)
            deductions = deductions - gift_correction
        limitation = parameters(period).gov.irs.deductions.itemized.limitation
        if limitation.applies and limitation.obbb.applies:
            entered_share = itemized_input_mask(
                tax_unit, period, "itemized_taxable_income_deductions_allowed_share"
            )
            if entered_share.all() or (
                not entered_share.any() and not np.any(gift_correction)
            ):
                return deductions * allowed_share
            total, reduction = itemized_amounts(tax_unit, period, parameters)
            ordinary = section_68_allowed_share(total, reduction)
            if entered_share.any():
                allowed_share = where(entered_share, allowed_share, ordinary)
            # Section 68 reduces the filers' own itemized deductions, so
            # recompute the allowed share without the gifts they cannot deduct.
            adjust = (
                (gift_correction != 0)
                & ~entered_share
                & ~itemized_input_mask(
                    tax_unit, period, "total_itemized_taxable_income_deductions"
                )
                & ~itemized_input_mask(
                    tax_unit, period, "itemized_taxable_income_deductions_reduction"
                )
                & (allowed_share == ordinary)
                & (reduction > 0)
                & (
                    reduction
                    == section_68_reduction_given_itemized_deductions(
                        tax_unit, period, parameters, total
                    )
                )
            )
            total = total - gift_correction
            reduction = section_68_reduction_given_itemized_deductions(
                tax_unit, period, parameters, total
            )
            filer_share = section_68_allowed_share(total, reduction)
            allowed_share = where(adjust, filer_share, allowed_share)
        return deductions * allowed_share
