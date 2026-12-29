from policyengine_us.model_api import *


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
        property_taxes = tax_unit_non_dep_add(tax_unit, period, ["real_estate_taxes"])
        cap = tax_unit("salt_cap", period)
        return min_(property_taxes, cap)
