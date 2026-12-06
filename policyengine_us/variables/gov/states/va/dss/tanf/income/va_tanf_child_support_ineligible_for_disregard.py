from policyengine_us.model_api import *


class va_tanf_child_support_ineligible_for_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support Virginia TANF counts in full"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Portion of the month's received support that counts in full, such "
        "as arrears or payments made directly to the family in addition to "
        "DCSE collections. Defaults to zero when the payment type is unknown."
    )
    reference = (
        # TANF Manual 305.4 A.20 and D.2.c, PDF pages 61, 74
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61"
    )
