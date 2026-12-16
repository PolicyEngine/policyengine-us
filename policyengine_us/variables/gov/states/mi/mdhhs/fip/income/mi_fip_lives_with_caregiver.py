from policyengine_us.model_api import *


class mi_fip_lives_with_caregiver(Variable):
    value_type = bool
    entity = Person
    label = "Lives with someone who provides care or supervision for Michigan FIP"
    documentation = "Includes the month the living arrangement or care ends."
    definition_period = MONTH
    defined_for = StateCode.MI
    # PDF pages 2-3
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/501.pdf#page=2"
    )
