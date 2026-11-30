from policyengine_us.model_api import *


class ca_federal_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal adjusted gross income on California Form 540 line 13"
    defined_for = StateCode.CA
    unit = USD
    definition_period = YEAR
    documentation = (
        "For a registered domestic partner with a recalculated federal AGI, "
        "supply the amount from the California RDP Adjustments Worksheet or "
        "pro forma federal return. Otherwise, use the actual federal AGI."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=FAM&sectionNum=297.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("adjusted_gross_income", period)
