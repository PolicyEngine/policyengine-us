from policyengine_us.model_api import *


class ok_other_adjustments(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma other adjustments"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OK
    documentation = (
        "Oklahoma adjustments to Oklahoma adjusted gross income reported on "
        "Schedule 511-C, entered as a positive amount, excluding adjustments "
        "PolicyEngine calculates separately (the line 1 military pay exclusion)."
    )
    reference = (
        # PDF pages 20-22, Schedule 511-C
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=20",
    )
