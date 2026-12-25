from policyengine_us.model_api import *


class va_tanf_child_support_ineligible_for_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support Virginia TANF counts in full"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Part of the month's child support that is paid directly to the "
        "family on top of what DCSE collects for it. The payment from DCSE "
        "already uses the month's disregard, so this part counts in full, "
        "and so does any other support that month. "
        "Do not include other arrears: the Appropriation Act and the "
        "regulation disregard child support without leaving them out."
    )
    reference = (
        # TANF Manual 305.4 D.2, exception c, PDF page 74
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=74"
    )
