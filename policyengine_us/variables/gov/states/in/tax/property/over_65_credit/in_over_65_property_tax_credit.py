from policyengine_us.model_api import *


class in_over_65_property_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana Over 65 Property Tax Credit"
    documentation = "Applies to property taxes first due and payable in 2026 or later."
    unit = USD
    definition_period = YEAR
    reference = (
        # SEA 1 (2025), sections 84 and 243, PDF pages 142 and 342
        "https://iga.in.gov/pdf-documents/124/2025/senate/bills/SB0001/SB0001.05.ENRH.pdf#page=142",
        "https://www.in.gov/counties/monroe/Departments/auditor/over-65/",
        "https://www.in.gov/dlgf/files/2025-memos/250612-Cockerill-Memo-Legislation-Affecting-Deductions%2C-Exemptions%2C-and-Credits.pdf#page=2",
    )
    defined_for = "in_over_65_property_tax_credit_eligible"

    def formula_2026(tax_unit, period, parameters):
        # SEA 1 section 243 starts with the 2025 assessment, payable in 2026.
        return min_(
            parameters(period).gov.states["in"].tax.property.over_65_credit.amount,
            add(tax_unit, period, ["real_estate_taxes"]),
        )
