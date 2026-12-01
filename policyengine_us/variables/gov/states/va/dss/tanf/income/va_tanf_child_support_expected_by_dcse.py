from policyengine_us.model_api import *


class va_tanf_child_support_expected_by_dcse(Variable):
    value_type = float
    entity = SPMUnit
    label = "Current child support expected by Virginia DCSE after TANF approval"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Current support DCSE is expected to collect after approval in the "
        "initial payment month. This amount uses part or all of the monthly "
        "disregard for calculating the initial TANF grant."
    )
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61"
