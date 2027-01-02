from policyengine_us.model_api import *


class ca_federal_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal adjusted gross income on California Form 540 line 13"
    defined_for = StateCode.CA
    unit = USD
    definition_period = YEAR
    documentation = (
        "Calculated from actual federal AGI. Enter any signed difference in "
        "ca_federal_agi_adjustment instead of entering ca_federal_agi directly."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=FAM&sectionNum=297.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html",
    )

    adds = ["adjusted_gross_income", "ca_federal_agi_adjustment"]
