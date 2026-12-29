from policyengine_us.model_api import *


class ak_pfd_state_input_source(Variable):
    value_type = int
    entity = Household
    definition_period = YEAR
    label = "Source of the supplied state input for Alaska PFD eligibility"
    hidden_input = True
