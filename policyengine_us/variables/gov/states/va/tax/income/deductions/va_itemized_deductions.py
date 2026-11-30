from policyengine_us.model_api import *


class va_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = "https://www.tax.virginia.gov/sites/default/files/taxforms/individual-income-tax/2021/schedule-2021.pdf"
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        p_va = parameters(period).gov.states.va.tax.income.deductions.itemized

        federal_charity = tax_unit("charitable_deduction", period)
        federal_casualty = tax_unit("casualty_loss_deduction", period)
        va_charity = tax_unit("va_charitable_deduction", period)
        va_casualty = tax_unit("va_casualty_loss_deduction", period)
        itm_deds_less_salt = (
            tax_unit("itemized_deductions_less_salt", period)
            + (va_charity - federal_charity)
            + (va_casualty - federal_casualty)
        )
        uncapped_state_and_local_tax = tax_unit(
            "state_and_local_sales_or_income_tax", period
        )
        uncapped_property_taxes = add(tax_unit, period, ["real_estate_taxes"])
        va_itm_deds = (
            itm_deds_less_salt + uncapped_property_taxes + uncapped_state_and_local_tax
        )

        conformity_agi = tax_unit("va_conformity_agi", period)

        filing_status = tax_unit("filing_status", period)
        applicable_amount = p_va.applicable_amount[filing_status]

        # Output if deductions are not limited
        itemized_ded_reduced_by_uncapped_state_and_local = max_(
            va_itm_deds - uncapped_state_and_local_tax, 0
        )
        if p_va.worksheet_allows_sales_tax:
            medical = tax_unit("va_medical_expense_deduction", period)
            federal_medical = tax_unit("medical_expense_deduction", period)
            elects_sales_tax = tax_unit("state_and_local_sales_tax_elected", period)
            capped_line_5a = tax_unit(
                "va_capped_state_and_local_sales_or_income_tax", period
            )
            itemized_ded_reduced_by_uncapped_state_and_local = max_(
                itm_deds_less_salt
                + (medical - federal_medical)
                + uncapped_property_taxes
                + where(elects_sales_tax, capped_line_5a, 0),
                0,
            )
        # Output if deductions are limited
        selected_ded_reduced_by_reduced_state_and_local = tax_unit(
            "va_reduced_itemized_deductions", period
        )
        return where(
            conformity_agi > applicable_amount,
            selected_ded_reduced_by_reduced_state_and_local,
            itemized_ded_reduced_by_uncapped_state_and_local,
        )
