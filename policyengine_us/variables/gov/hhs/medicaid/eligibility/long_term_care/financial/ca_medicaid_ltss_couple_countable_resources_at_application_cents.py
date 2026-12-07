from policyengine_us.model_api import *


class ca_medicaid_ltss_couple_countable_resources_at_application_cents(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = -1
    label = "California Medi-Cal LTSS couple countable resources at application (cents)"
    documentation = (
        "Optional exact integer-cent override for "
        "ca_medicaid_ltss_couple_countable_resources_at_application above float32 precision."
    )
    reference = (
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c90-01.pdf#page=102",
    )

    def formula(person, period, parameters):
        return np.full(person.count, -1, dtype=np.int64)
