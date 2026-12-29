from policyengine_us.model_api import *


class ok_tanf_receives_ssi(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives SSI for Oklahoma TANF"
    reference = "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561"
    defined_for = StateCode.OK

    def formula_2023_07_01(person, period, parameters):
        return person("receives_ssi", period) | (person("ssi", period) > 0)
