from policyengine_us.model_api import *


class ssi_payment_was_allocated(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for SSI payments allocated from annual inputs"
    definition_period = MONTH
    hidden_input = True
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
    )
