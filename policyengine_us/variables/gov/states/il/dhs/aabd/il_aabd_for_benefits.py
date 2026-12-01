from policyengine_us.model_api import *


class il_aabd_for_benefits(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Illinois AABD cash included in benefit totals"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=13233"

    adds = ["il_aabd"]
