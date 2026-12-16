from policyengine_us.model_api import *


class ia_fip_excluded_for_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Iowa FIP for receiving SSI or State Supplementary Assistance"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://hhs.iowa.gov/media/3968/download#page=49"
    documentation = (
        "Include continuing SSI (including medical-only SSI) and countable "
        "State Supplementary Assistance. Set this input for reported "
        "supplementary assistance or to apply the agency's effective month. "
        "Pending applications and retroactive-only SSI do not cause exclusion."
    )

    def formula(person, period, parameters):
        return person("receives_ssi", period) | (person("ssi", period) > 0)
