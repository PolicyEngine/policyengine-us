from policyengine_us.model_api import *


class il_pfae_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Illinois Preschool For All Expansion (PFAE)"
    definition_period = YEAR
    reference = (
        "https://idec.illinois.gov/forproviders/preschool-for-all.html",
        "https://www.isbe.net/Documents/pdg-eg-grant-enrollment-form.pdf#page=2",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # Children who meet basic eligibility qualify with a highest priority
        # factor or at least two secondary priority factors.
        basic_eligible = person("il_pfae_basic_eligible", period)
        has_highest_priority = person("il_pfae_has_highest_priority_factor", period)
        secondary_count = person("il_pfae_secondary_priority_factor_count", period)
        return basic_eligible & (has_highest_priority | (secondary_count >= 2))
