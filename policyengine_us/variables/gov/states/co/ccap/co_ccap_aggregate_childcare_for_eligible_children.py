from policyengine_us.model_api import *


class co_ccap_aggregate_childcare_for_eligible_children(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "The aggregate child care bill covers only children eligible for Colorado CCAP"
    )
    documentation = (
        "Set this flag only when the monthly SPM-unit bill covers care for "
        "every eligible child and no one else. The model divides the bill "
        "evenly among them. If an eligible child is not in care, report "
        "charges by child instead. Section 3.124(P)(3) bases the additional "
        "fee on the children for whom the family requests care."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=84",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        return False
