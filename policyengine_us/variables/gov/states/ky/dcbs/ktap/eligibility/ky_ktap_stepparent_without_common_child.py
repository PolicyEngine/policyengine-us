from policyengine_us.model_api import *


class ky_ktap_stepparent_without_common_child(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky K-TAP stepparent without a common child"
    documentation = (
        "Mark this person even when supplying ky_ktap_attributed_income. "
        "The group amount alone cannot identify whose wages to exclude."
    )
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=3"
    defined_for = StateCode.KY
