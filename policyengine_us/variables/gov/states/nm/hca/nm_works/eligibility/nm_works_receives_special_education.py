from policyengine_us.model_api import *


class nm_works_receives_special_education(Variable):
    value_type = bool
    entity = Person
    label = "Receiving New Mexico-regulated special education"
    definition_period = MONTH
    defined_for = StateCode.NM
    documentation = "Whether the student receives special education services regulated by the New Mexico Public Education Department this month. Supply a current valid IEP through has_individualized_education_program."
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0420.html"
