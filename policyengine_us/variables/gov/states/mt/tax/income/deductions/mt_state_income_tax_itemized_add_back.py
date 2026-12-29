from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)
from policyengine_us.tools.schedule_a_line_5a import line_5a_state_income_tax


class mt_state_income_tax_itemized_add_back(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Montana addback of state income tax deducted in federal itemized deductions"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=15",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=22",
    )
    defined_for = StateCode.MT

    def formula_2024(tax_unit, period, parameters):
        itemizes = tax_unit("tax_unit_itemizes", period)
        # The federal itemized aggregate includes wagering losses once.
        itemized = tax_unit("itemized_taxable_income_deductions", period)
        standard = tax_unit("standard_deduction", period)
        salt = tax_unit("salt_deduction", period)
        # State income tax on federal Schedule A line 5a, zero when line 5a
        # holds sales tax. A supplied line 5a sets the amount.
        state_income_tax = line_5a_state_income_tax(tax_unit, period)
        local_income_tax = add(tax_unit, period, ["local_income_tax"])
        property_taxes = filer_real_estate_taxes(tax_unit, period) + max_(
            0, tax_unit("mt_federal_itemized_personal_property_taxes", period)
        )
        other_taxes = local_income_tax + property_taxes
        # Worksheet B isolates state income tax after the federal SALT cap.
        # Business-level state tax additions are separate from this ceiling.
        deducted_state_income_tax = max_(0, min_(state_income_tax, salt - other_taxes))
        ceiling = max_(0, itemized - standard)
        return itemizes * min_(deducted_state_income_tax, ceiling)
