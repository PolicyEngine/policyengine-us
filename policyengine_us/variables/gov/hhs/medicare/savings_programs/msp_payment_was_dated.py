from policyengine_us.model_api import *


class msp_payment_was_dated(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for MSP payments entered for a month"
    definition_period = MONTH
    hidden_input = True
    documentation = (
        "Records positive msp values that were entered for the month itself. "
        "When another person enters a yearly total, Core can also hold a "
        "person's earlier payment in later months. That doesn't establish "
        "participation in those months for Extra Help carryover."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
    )
