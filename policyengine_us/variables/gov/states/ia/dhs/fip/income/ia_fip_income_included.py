from policyengine_us.model_api import *


class ia_fip_income_included(Variable):
    value_type = bool
    entity = Person
    label = "Iowa FIP counts this person's nonexempt income"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://hhs.iowa.gov/media/3970/download#page=7"

    def formula(person, period, parameters):
        role = person("ia_fip_caretaker_role", period)
        parent = role == role.possible_values.PARENT
        # Immigration-ineligible parents still contribute income. SSI recipients do not.
        return person("ia_fip_group_member", period) | (
            parent & ~person("ia_fip_excluded_for_ssi", period)
        )
