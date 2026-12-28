from policyengine_us.model_api import *


class in_tanf_is_participating_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Participates in the Indiana TANF grant"
    defined_for = StateCode.IN
    # FSSA 3215.05.15 and 3215.05.20, PDF pages 22-23
    reference = "https://www.in.gov/fssa/dfr/files/3200.pdf#page=22"

    def formula(person, period, parameters):
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        return eligible_status & ~on_ssi
