from policyengine_us.model_api import *


class co_tanf_direct_child_support_received(Variable):
    value_type = float
    entity = SPMUnit
    label = "Direct child support received for Colorado Works"
    documentation = (
        "Before April 2017, enter direct payments for each month. "
        "Enter zero for county pass-throughs only, or -1 for unknown route."
    )
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    default_value = -1
    set_input = None
    reference = "9 CCR 2503-6, November 2016, section 3.605.3.E.1–2, p. 53"
