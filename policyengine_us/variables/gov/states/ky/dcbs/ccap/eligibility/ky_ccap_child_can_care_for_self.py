from policyengine_us.model_api import *


class ky_ccap_child_can_care_for_self(Variable):
    value_type = bool
    entity = Person
    label = "Child can care for themselves for Kentucky CCAP"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/kar/titles/922/002/160/"
    documentation = (
        "Under 922 KAR 2:160 Section 3(1)(b), enter yes for a child aged "
        "13 to 18 with a disability or developmental delay whom no health "
        "professional has found physically or mentally incapable of caring "
        "for themselves. The default no means not entered."
    )
