from policyengine_us.model_api import *


class ia_fip_receives_state_supplementary_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Receives State Supplementary Assistance for Iowa FIP purposes"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://hhs.iowa.gov/media/3968/download#page=50"
    documentation = (
        "Iowa treats a recipient of mandatory or optional State Supplementary "
        "Assistance, and the dependent counted in a dependent person benefit, "
        "like an SSI recipient."
    )
