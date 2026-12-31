from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)


class de_capped_real_estate_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Delaware capped real estate tax"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.delaware.gov/2022/TY22_PIT-RSA_2022-02_PaperInteractive.pdf",  # § 1109
        "https://delcode.delaware.gov/title30/c011/sc02/index.html",
        # Delaware PIT-RSA line 5f directs high-income filers to the SALT worksheet.
        "https://revenuefiles.delaware.gov/2025/PITForms_Instructions/Instructions/PIT-RES_Instructions_2025-01.pdf#page=12",
        # Section 164(b)(7)(B) sets the income phase-down and floor.
        "https://uscode.house.gov/us/usc/t26/s164/#b-7",
    )
    defined_for = StateCode.DE

    def formula(tax_unit, period, parameters):
        real_estate_tax = filer_real_estate_taxes(tax_unit, period)
        cap = tax_unit("salt_cap", period)
        return min_(real_estate_tax, cap)
