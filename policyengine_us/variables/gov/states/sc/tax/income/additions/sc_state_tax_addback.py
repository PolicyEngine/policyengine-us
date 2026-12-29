from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)


class sc_state_tax_addback(Variable):
    value_type = float
    entity = TaxUnit
    label = "South Carolina State Tax addback"
    unit = USD
    definition_period = YEAR
    documentation = (
        "To reproduce the 2025 filed return, set state_and_local_sales_or_income_tax "
        "to the elected amount on Schedule A line 5a when it differs from the model. "
        "Match real_estate_taxes to line 5b, personal_property_taxes to line 5c, "
        "salt_deduction to line 5e, and itemized_taxable_income_deductions to line 17. "
        "Set tax_unit_itemizes to the federal election if it differs from the model."
    )
    reference = (
        # PDF pages 5–6
        "https://dor.sc.gov/sites/dor/files/forms/SC1040Instr_2025.pdf#page=5",
        "https://dor.sc.gov/sites/dor/files/forms/SC1040Instr_2024.pdf#page=6",
        "https://dor.sc.gov/forms-site/Forms/SC1040_2022.pdf#page=2",
        "https://dor.sc.gov/forms-site/Forms/SC1040inst_2022.pdf#page=2",
        "https://www.scstatehouse.gov/code/t12c006.php",  # SECTION 12-6-1130 (2)
    )
    defined_for = StateCode.SC

    def formula(tax_unit, period, parameters):
        p_us = parameters(period).gov.irs.deductions

        us_itemizing = tax_unit("tax_unit_itemizes", period)
        standard_deduction = tax_unit("standard_deduction", period)
        filing_status = tax_unit("filing_status", period)
        eligible = filing_status != filing_status.possible_values.SEPARATE
        # line 1
        federal_itemized_deduction = (
            tax_unit("itemized_taxable_income_deductions", period) * us_itemizing
        )
        # line 2
        federal_standard_deduction = standard_deduction * eligible
        # line 3
        less_itm_amount = max_(
            0, federal_itemized_deduction - federal_standard_deduction
        )
        # line 4
        salt = tax_unit("state_and_local_sales_or_income_tax", period)
        # line 5
        property_taxes = filer_real_estate_taxes(tax_unit, period) + tax_unit(
            "personal_property_tax_deduction", period
        )
        if period.start.year == 2025:
            limit = tax_unit("salt_cap", period)
        else:
            limit = p_us.itemized.salt_and_real_estate.cap[filing_status]
        less_income_amount = max_(
            0,
            limit - property_taxes,
        )
        # compare line 3,4,5. get the minimum
        salt_or_income = min_(salt, less_income_amount)
        return min_(salt_or_income, less_itm_amount)
