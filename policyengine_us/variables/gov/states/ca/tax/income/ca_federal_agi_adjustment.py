from policyengine_us.model_api import *


class ca_federal_agi_adjustment(Variable):
    value_type = float
    default_value = 0
    entity = TaxUnit
    label = "Adjustment to federal AGI for California Form 540 line 13"
    defined_for = StateCode.CA
    unit = USD
    definition_period = YEAR
    documentation = (
        "Enter recalculated federal AGI from the California RDP Adjustments "
        "Worksheet or pro forma return minus actual federal AGI. Enter a "
        "negative amount if recalculated AGI is lower."
    )
    reference = "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html"
