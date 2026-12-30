from policyengine_us.model_api import *


class dc_power_unemployment_received(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives unemployment compensation in the DC POWER benefit month"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)(3)"
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        report = person("dc_power_receives_unemployment_compensation", period)
        estimated = person("total_unemployment_compensation", period) > 0
        return where(report == 0, estimated, report == 1)
