from policyengine_us.model_api import *


class tx_medicaid_family_medically_needy_resources_entered(Variable):
    value_type = bool
    entity = Person
    label = "Monthly Texas family medically needy resources explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes a reported zero from a missing applicant amount."
