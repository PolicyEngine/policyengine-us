from policyengine_us.model_api import *


class wy_power_emancipated(Variable):
    value_type = bool
    entity = Person
    label = "Emancipated minor for Wyoming POWER"
    definition_period = MONTH
    reference = "https://rules.wyo.gov/AjaxHandler.ashx?handler=GetRuleVersionHTML&RULE_VERSION_ID=12715"
    documentation = (
        "Supply true for an emancipated minor excluded under POWER Ch. 1 §9(a)(iii)."
    )
    defined_for = StateCode.WY
