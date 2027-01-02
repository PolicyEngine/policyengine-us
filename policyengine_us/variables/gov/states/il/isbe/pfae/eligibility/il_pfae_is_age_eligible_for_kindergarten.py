from policyengine_us.model_api import *


class il_pfae_is_age_eligible_for_kindergarten(Variable):
    value_type = bool
    entity = Person
    label = "Child is old enough for kindergarten in the Illinois PFAE school year"
    documentation = (
        "Whether the child was five on or before September 1 of the school year "
        "in question. False, the default, also stands for not entered."
    )
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = "https://www.isbe.net/Documents/Preschool_for_All_Implementation_Manual.pdf#page=8"
