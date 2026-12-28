from policyengine_us.model_api import *


class id_tafi_child_has_married(Variable):
    value_type = bool
    entity = Person
    label = "Has married by the Idaho TAFI eligibility month"
    documentation = (
        "Set true for a married child "
        "whose spouse lives elsewhere or for a child whose marriage ended."
    )
    definition_period = MONTH
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=10"
    )
