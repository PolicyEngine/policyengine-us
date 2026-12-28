from policyengine_us.model_api import *


class mi_fip_direct_child_support(Variable):
    value_type = float
    entity = Person
    label = "Michigan FIP court-ordered direct child support for a child at home"
    documentation = "Portion of mi_fip_child_support that is court-ordered support paid directly for a child living at home. An entry carries forward to later months until another replaces it."
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=10"
    )
