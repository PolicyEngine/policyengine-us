from policyengine_us.model_api import *


class id_salt_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho SALT deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/title63/t63ch30/sect63-3022/",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-01-2023.pdf#page=8",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=10",
    )
    defined_for = StateCode.ID

    def formula(tax_unit, period):
        income_or_sales_tax = tax_unit("state_and_local_sales_or_income_tax", period)
        total_salt = tax_unit("salt", period)
        # Schedule A line 5d less line 5a leaves both property tax lines.
        property_taxes = max_(0, total_salt - income_or_sales_tax)
        salt_cap = tax_unit("salt_cap", period)
        salt_claimed = min_(total_salt, salt_cap)
        # Idaho Code 63-3022(j)(2) excludes income or sales tax in the federal deduction.
        return max_(salt_claimed - property_taxes, 0)
