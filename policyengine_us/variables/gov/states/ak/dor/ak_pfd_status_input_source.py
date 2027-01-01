from policyengine_us.model_api import *


class ak_pfd_status_input_source(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Source of the supplied immigration input for Alaska PFD eligibility"
    hidden_input = True
