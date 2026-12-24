from policyengine_us.model_api import *


class msp_dated_payment(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Internal record of MSP payments entered with their months"
    definition_period = MONTH
    hidden_input = True
    documentation = (
        "The part of a person's own msp entries that names this month: a "
        "month, whole months given in days, or a run of fewer than twelve "
        "months, split equally. An amount that Core copies into a month for "
        "somebody who didn't enter it isn't recorded here."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
    )
