from policyengine_us.model_api import *


class is_affected_by_natural_disaster(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Household is affected by a declared natural disaster"
    documentation = (
        "Whether a declared natural disaster has harmed this household. Programs "
        "that read it apply their own look-back periods."
    )
