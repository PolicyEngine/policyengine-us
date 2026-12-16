from policyengine_us.model_api import *


class mi_fip_direct_child_support(Variable):
    value_type = float
    entity = Person
    label = "Michigan FIP court-ordered direct child support for a child at home"
    documentation = "Portion of child_support_received that is court-ordered direct support for a child living at home."
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=10"
    )
