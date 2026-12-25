from policyengine_us.model_api import *


class wy_power_both_parents_natural_or_adoptive(Variable):
    value_type = bool
    entity = Person
    label = "Both linked parents are natural or adoptive parents for Wyoming POWER"
    definition_period = MONTH
    reference = "https://rules.wyo.gov/AjaxHandler.ashx?handler=GetRuleVersionHTML&RULE_VERSION_ID=12715"
    documentation = (
        "Confirm both relationships for the child in common under Ch. 1 "
        "§9(a)(iii) and (v)(B). Parent IDs alone can include a nonadoptive "
        "stepparent."
    )
    defined_for = StateCode.WY
