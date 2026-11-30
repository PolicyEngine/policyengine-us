from policyengine_us.model_api import *


class id_salt_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho SALT deduction"
    unit = USD
    definition_period = YEAR
    reference = "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-01-2023.pdf#page=8"
    defined_for = StateCode.ID

    def formula(tax_unit, period, parameters):
        state_and_local_tax = tax_unit("state_and_local_sales_or_income_tax", period)
        # If the salt amount is above the federal cap, Idaho applies separate limitations
        filing_status = tax_unit("filing_status", period)
        cap = parameters(period).gov.irs.deductions.itemized.salt_and_real_estate.cap[
            filing_status
        ]
        # Federal Schedule A line 5b - State and local real estate taxes
        # Federal Schedule A line 5c - State and local personal property taxes
        property_taxes = add(
            tax_unit, period, ["real_estate_taxes", "personal_property_tax_deduction"]
        )
        salt_above_cap = state_and_local_tax + property_taxes > cap
        # When line 5d exceeds the limit, subtract lines 5b and 5c from line 5e.
        salt_deducted = tax_unit("salt_deduction", period)
        deductible_income_tax = max_(0, salt_deducted - property_taxes)
        return where(salt_above_cap, deductible_income_tax, state_and_local_tax)
