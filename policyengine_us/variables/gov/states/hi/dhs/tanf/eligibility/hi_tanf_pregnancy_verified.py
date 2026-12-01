from policyengine_us.model_api import *


class hi_tanf_pregnancy_verified(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF pregnancy documentation verified"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18",
    )
    defined_for = StateCode.HI
    documentation = "Reported pregnancy and month are treated as verified unless this input is false."
    default_value = True
