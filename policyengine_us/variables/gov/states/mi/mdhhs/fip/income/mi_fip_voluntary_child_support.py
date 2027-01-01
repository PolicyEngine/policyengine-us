from policyengine_us.model_api import *


class mi_fip_voluntary_child_support(Variable):
    value_type = float
    entity = Person
    label = "Michigan FIP voluntary child support"
    documentation = "Portion of mi_fip_child_support that is voluntary support, which gets the group disregard. An entry carries forward to later months until another replaces it."
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=11"
    )
