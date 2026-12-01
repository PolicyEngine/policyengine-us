from policyengine_us.model_api import *


class co_tanf_current_child_support_received(Variable):
    value_type = float
    entity = SPMUnit
    label = "Current child support received for Colorado Works redetermination"
    documentation = "Total current child support received by the unit in the month, excluding payments on arrears."
    unit = USD
    definition_period = MONTH
    set_input = None
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"
