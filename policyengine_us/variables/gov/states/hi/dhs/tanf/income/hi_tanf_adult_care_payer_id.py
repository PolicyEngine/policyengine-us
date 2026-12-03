from policyengine_us.model_api import *


class hi_tanf_adult_care_payer_id(Variable):
    value_type = int
    entity = Person
    label = "Hawaii TANF payer of an incapacitated adult's care"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=5",
    )
    defined_for = StateCode.HI
    documentation = "The worker's person_id, reported on the adult who receives care. A unique worker in the SPM unit is inferred when no payer is reported."
    default_value = -1
