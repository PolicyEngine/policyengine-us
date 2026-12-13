from policyengine_us.model_api import *


class state_code_str(Variable):
    value_type = str
    entity = Household
    label = "State code (string)"
    documentation = "State code variable, stored as a string"
    definition_period = YEAR
    # The default of state_code. Core gives a household it adds each input's
    # default, and an empty string isn't a state.
    default_value = "CA"

    def formula(household, period, parameters):
        return household("state_code", period).decode_to_str()
