from policyengine_us.model_api import *


class va_tanf_support_disregard_used_by_dcse(Variable):
    value_type = float
    entity = SPMUnit
    label = "Virginia TANF support disregard already used by a DCSE payment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Child support that DCSE collected and passed on to the family for the "
        "month, up to the monthly disregard. It uses that part of the disregard, "
        "so other support the family gets directly can use only the rest. Do not "
        "also enter the DCSE payment as child support received."
    )
    reference = (
        # TANF Manual 305.4 D.2, exception c, PDF page 74
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=74"
    )
