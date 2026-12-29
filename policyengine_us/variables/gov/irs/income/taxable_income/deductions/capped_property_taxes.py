from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)


class capped_property_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Local real estate taxes limited by the federal SALT cap"
    unit = USD
    documentation = "Local real estate taxes limited by the federal SALT cap."
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
        # Section 70120 amends 26 U.S.C. 164(b)(6) and (7).
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=7",
    )

    def formula(tax_unit, period, parameters):
        property_taxes = filer_real_estate_taxes(tax_unit, period)
        cap = tax_unit("salt_cap", period)
        return min_(property_taxes, cap)
