from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)


class id_salt_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho SALT deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # Idaho allows itemized deductions except state or local income taxes
        # and general sales taxes.
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022/",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-01-2023.pdf#page=8",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=10",
    )
    defined_for = StateCode.ID

    def formula(tax_unit, period, parameters):
        state_and_local_tax = tax_unit("state_and_local_sales_or_income_tax", period)
        # Only the income or sales tax inside the federal deduction comes out, so
        # compare line 5d with the filer's own limit, after the income phase-down.
        cap = tax_unit("salt_cap", period)
        # Federal Schedule A line 5b - State and local real estate taxes
        # Federal Schedule A line 5c - State and local personal property taxes
        property_taxes = filer_real_estate_taxes(tax_unit, period) + tax_unit(
            "personal_property_tax_deduction", period
        )
        salt_above_cap = state_and_local_tax + property_taxes > cap
        # When line 5d exceeds the limit, subtract lines 5b and 5c from line 5e.
        salt_deducted = tax_unit("salt_deduction", period)
        deductible_income_tax = max_(0, salt_deducted - property_taxes)
        return where(salt_above_cap, deductible_income_tax, state_and_local_tax)
