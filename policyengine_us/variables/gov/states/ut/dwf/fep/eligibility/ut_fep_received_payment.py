from policyengine_us.model_api import *


class ut_fep_received_payment(Variable):
    value_type = bool
    entity = Person
    label = "Received a Utah Family Employment Program payment this month"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=126"
    documentation = (
        "Report actual Utah FEP receipt for this person in the payment month. "
        "Omitted months default to false."
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
