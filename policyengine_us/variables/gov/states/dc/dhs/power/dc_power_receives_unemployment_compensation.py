from policyengine_us.model_api import *


class dc_power_receives_unemployment_compensation(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives unemployment compensation in the DC POWER benefit month"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)(3)"
    documentation = "Supply known monthly receipt to override the annual estimate."

    def formula(person, period, parameters):
        return person("total_unemployment_compensation", period) > 0
