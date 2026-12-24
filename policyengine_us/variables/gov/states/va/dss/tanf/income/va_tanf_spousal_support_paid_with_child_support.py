from policyengine_us.model_api import *


class va_tanf_spousal_support_paid_with_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Spousal support paid under the same order as child support for Virginia TANF"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Part of the month's alimony income that is current support paid under "
        "the same order as current child support. It shares the monthly child "
        "support disregard. Also report the amount as alimony income."
    )
    reference = (
        # TANF Manual 305.4, PDF pages 61, 73-74
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61"
    )
