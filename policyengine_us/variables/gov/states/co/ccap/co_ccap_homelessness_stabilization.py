from policyengine_us.model_api import *


class co_ccap_homelessness_stabilization(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Colorado CCCAP homelessness stabilization is authorized"
    documentation = (
        "The family is experiencing homelessness and has an authorized CCCAP "
        "stabilization period covering this month."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    # PDF pages 39-40
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=39"

    def formula(spm_unit, period, parameters):
        # Verification applies to the reported month.
        return spm_unit.filled_array(False)
