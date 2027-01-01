from policyengine_us.model_api import *


class mi_fip_reported_caregiver(Variable):
    value_type = bool
    entity = Person
    label = "Reported to live with someone who provides care or supervision for Michigan FIP"
    documentation = (
        "Enter this for a caregiver who is under 18 or outside the SPM unit. "
        "Includes the month that the care ends. "
        "An entry carries forward to later months until another replaces it."
    )
    definition_period = MONTH
    defined_for = StateCode.MI
    # PDF pages 2-3
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/501.pdf#page=2"
    )
