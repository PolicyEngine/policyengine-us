from policyengine_us.model_api import *


class nc_tanf_receives_ssi(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives SSI for North Carolina Work First budgeting"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        return (person("ssi", period) > 0) | person("receives_ssi", period)
