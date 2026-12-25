from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_countable_resources_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS community spouse countable resources explicit input marker"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal per-person marker indicating whether "
        "medicaid_ltss_community_spouse_countable_resources was explicitly "
        "supplied for this person in this month, isolating start-month "
        "resource fallbacks per person."
    )

    def formula(person, period, parameters):
        return False
