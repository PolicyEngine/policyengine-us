from policyengine_us.model_api import *


class ct_c4k_special_needs_supplement_approved(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Child has an approved Care 4 Kids special needs rate supplement"
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/getDocument?guid=%7B720DE237-7CE5-4717-BF51-6CE2D5D7D32E%7D#page=2",
        "https://www.ctoec.org/forms-documents/c4k-transmittals-payment-calculator-c-special-needs.pdf#page=1",
    )
