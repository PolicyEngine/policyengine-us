from policyengine_us.model_api import *


class dc_tanf_receives_ssi(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives Supplemental Security Income in the DC TANF benefit month"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(e)(1)"
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        return person("receives_ssi", period) | (person("ssi", period) > 0)
