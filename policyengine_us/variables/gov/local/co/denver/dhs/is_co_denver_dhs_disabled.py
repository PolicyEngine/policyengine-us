from policyengine_us.model_api import *


class is_co_denver_dhs_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Denver DHS disabled"
    documentation = (
        "Meets the Denver Property Tax Relief Program disability test: has a "
        "disability and receives a qualifying public benefit payment from "
        "the Social Security Administration or the State of Colorado."
    )
    reference = "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2"

    def formula(person, period, parameters):
        disabled = person("is_disabled", period)
        receives_qualifying_benefit = (
            (person("social_security", period) > 0)
            | (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | (person("co_oap", period) > 0)
            | (person("co_state_supplement", period) > 0)
        )
        return disabled & receives_qualifying_benefit
