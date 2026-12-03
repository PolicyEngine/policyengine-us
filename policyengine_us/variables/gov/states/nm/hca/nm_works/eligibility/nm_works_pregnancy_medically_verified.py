from policyengine_us.model_api import *


class nm_works_pregnancy_medically_verified(Variable):
    value_type = bool
    entity = Person
    label = "Pregnancy medically verified for New Mexico Works"
    definition_period = MONTH
    defined_for = StateCode.NM
    documentation = "Whether a medical report verifies the pregnancy for this month's determination."
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
