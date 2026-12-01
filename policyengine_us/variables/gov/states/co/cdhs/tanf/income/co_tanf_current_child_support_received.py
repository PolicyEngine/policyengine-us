from policyengine_us.model_api import *


class co_tanf_current_child_support_received(Variable):
    value_type = float
    entity = SPMUnit
    label = "Current child support received for Colorado Works"
    documentation = (
        "Total current child support received by the unit in the month, "
        "excluding payments on arrears. Use zero for a month with no "
        "current payments. The default of -1 marks an unreported month."
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    set_input = None
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"
