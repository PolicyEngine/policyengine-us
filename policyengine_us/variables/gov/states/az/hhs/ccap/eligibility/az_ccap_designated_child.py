from policyengine_us.model_api import *


class az_ccap_designated_child(Variable):
    value_type = bool
    entity = Person
    label = "Child designated by the family for Arizona Child Care Assistance"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=37"
    documentation = (
        "Mark exactly six children in each family. With any other number marked, "
        "the six youngest eligible children count (R6-5-4918(D)(3)). For a replacement, "
        "remove the child the family identified as leaving authorized care."
    )
