from policyengine_us.model_api import *


class ia_fip_excluded_for_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Iowa FIP for receiving SSI or State Supplementary Assistance"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://hhs.iowa.gov/media/3968/download#page=49"
    documentation = (
        "Continuing SSI, including medical-only SSI, removes a person from the "
        "group unless ia_fip_ssi_exclusion_not_in_effect says it doesn't yet. "
        "Supply this variable itself for reported State Supplementary Assistance."
    )

    def formula(person, period, parameters):
        has_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        return has_ssi & ~person("ia_fip_ssi_exclusion_not_in_effect", period)
