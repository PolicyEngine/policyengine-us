from policyengine_us.model_api import *


class was_in_foster_care(Variable):
    value_type = bool
    entity = Person
    label = "Person has been in a qualifying foster care placement"
    definition_period = YEAR
