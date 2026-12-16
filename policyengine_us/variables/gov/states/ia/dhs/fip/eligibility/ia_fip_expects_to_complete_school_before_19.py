from policyengine_us.model_api import *


class ia_fip_expects_to_complete_school_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Iowa FIP student is expected to complete secondary school before age 19"
    definition_period = MONTH
    reference = "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1"
