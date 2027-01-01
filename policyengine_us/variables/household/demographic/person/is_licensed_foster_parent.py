from policyengine_us.model_api import *


class is_licensed_foster_parent(Variable):
    value_type = bool
    entity = Person
    label = "Is a licensed foster parent"
    documentation = (
        "Whether this person is licensed to provide foster care in their home. "
        "It is false unless entered, so enter it for each licensed parent. The "
        "model doesn't infer it from tax filing or from a foster child living "
        "in the home."
    )
    definition_period = MONTH
    default_value = False
    reference = "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=8"
