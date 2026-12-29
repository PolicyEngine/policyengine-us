from policyengine_us.model_api import *


class medicaid_family_medically_needy_resources_entered(Variable):
    value_type = bool
    entity = Person
    label = "Family Medicaid monthly resources explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes an applicant's report from a missing monthly value."
