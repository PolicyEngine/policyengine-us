from policyengine_us.model_api import *


class dc_power_receives_unemployment_compensation(Variable):
    value_type = int
    set_input = set_input_dispatch_by_period
    entity = Person
    definition_period = MONTH
    label = "Reported unemployment receipt for DC POWER"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)(3)"
    documentation = "0 = unreported, 1 = received, 2 = not received."

    def formula(person, period, parameters):
        return person.filled_array(0)
