from policyengine_us.model_api import *


class wy_power_graduates_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Expected to graduate from high school before age 19 for Wyoming POWER"
    definition_period = MONTH
    reference = "https://rules.wyo.gov/AjaxHandler.ashx?handler=GetRuleVersionHTML&RULE_VERSION_ID=12715"
    documentation = (
        "Supply the expected graduation determination for an 18-year-old "
        "under POWER Ch. 1 §6(a). Attendance alone does not establish "
        "timely "
        "graduation."
    )
    defined_for = StateCode.WY
