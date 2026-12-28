from policyengine_us.model_api import *


class va_tanf_child_support_received(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support received for Virginia TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Child support received by the assistance unit in the month, "
        "without spousal support, which is alimony income. "
        "Use actual receipts when known, excluding support passed through "
        "or returned by DCSE that Virginia excludes from income. "
        "Otherwise, use the nonnegative monthly share of annual child support."
    )
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61"

    def formula(spm_unit, period, parameters):
        return max_(add(spm_unit, period, ["child_support_received"]), 0)
