from policyengine_us.model_api import *


class ak_pfd_domicile_input_source(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Whether an answer on U.S. domicile was supplied for Alaska PFD eligibility"
    hidden_input = True
