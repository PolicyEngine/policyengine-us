from policyengine_us.model_api import *


class sc_ccap_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Whether the family is currently enrolled in South Carolina CCAP"
    documentation = "Set to true for a continuing award with no break in service."
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=114"
    )
