from policyengine_us.model_api import *


class msp_payment_was_allocated(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for MSP payments allocated from annual inputs"
    definition_period = MONTH
    hidden_input = True
    documentation = (
        "Records positive monthly msp values that Core allocated from an "
        "annual total. The allocation does not establish the month of "
        "participation for Extra Help carryover."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
    )
