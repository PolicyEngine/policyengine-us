from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_line_5a import sales_tax_elected
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_given_contribution_base,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction_for_non_itemizers import (
    charitable_deduction_eligible_members,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions_reduction import (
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
        deductions = tax_unit("itemized_deductions_less_salt", period) + allowed_taxes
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
        simulation = tax_unit.simulation
        charitable_counted = (
            "charitable_deduction"
            in parameters(period).gov.irs.deductions.itemized_deductions
            and not simulation.tax_benefit_system.get_variable(
                "charitable_deduction"
            ).is_neutralized
        )

        def supplied(*variables):
            return any(
                period
                in simulation.get_holder(variable).get_input_periods(
                    simulation.branch_name
                )
                for variable in variables
            )

        if not charitable_counted or supplied(
            "charitable_deduction", "itemized_deductions_less_salt"
        ):
            return deductions * allowed_share
        gift_correction = all_gifts - filer_gifts
        deductions -= gift_correction
        limitation = parameters(period).gov.irs.deductions.itemized.limitation
        if (
            limitation.applies
            and limitation.obbb.applies
            and (gift_correction != 0).any()
            and not supplied(
                "total_itemized_taxable_income_deductions",
                "itemized_taxable_income_deductions_reduction",
                "itemized_taxable_income_deductions_allowed_share",
            )
        ):
            # Section 68 reduces the filers' own itemized deductions, so
            # recompute the allowed share without the gifts they cannot deduct.
            total = (
                tax_unit("total_itemized_taxable_income_deductions", period)
                - gift_correction
            )
            reduction = section_68_reduction_given_itemized_deductions(
                tax_unit, period, parameters, total
            )
            filer_share = np.ones_like(total, dtype=np.float64)
            mask = total > 0
            filer_share[mask] = 1 - np.divide(
                reduction[mask], total[mask], dtype=np.float64
            )
            allowed_share = where(gift_correction != 0, filer_share, allowed_share)
        return deductions * allowed_share
