from policyengine_us.model_api import *


class msp_undated_payment(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Internal record of MSP payments entered without their months"
    definition_period = MONTH
    hidden_input = True
    documentation = (
        "This open month's equal share of what a person's own msp entries of "
        "twelve months or more add to their dated entries. The total "
        "confirms participation, but not in which months. A value of -1 "
        "marks a month that the person's other entries leave with $0."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
    )
