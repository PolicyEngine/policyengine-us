from policyengine_us.model_api import *


class ky_ktap_receives_state_supplementation(Variable):
    value_type = bool
    entity = Person
    label = "Receives Kentucky State Supplementation"
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=3"
    defined_for = StateCode.KY
