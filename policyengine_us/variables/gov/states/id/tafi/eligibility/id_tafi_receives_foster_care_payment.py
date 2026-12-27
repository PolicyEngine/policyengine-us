from policyengine_us.model_api import *


class id_tafi_receives_foster_care_payment(Variable):
    value_type = bool
    entity = Person
    label = "Foster care payment in effect for this person for Idaho TAFI"
    documentation = "Report a payment for the child, not foster placement alone."
    definition_period = MONTH
    reference = (
        # Archived § 113.02, then current § 100.04
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=8",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )
