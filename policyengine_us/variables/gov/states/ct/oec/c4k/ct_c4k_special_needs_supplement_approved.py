from policyengine_us.model_api import *


class ct_c4k_special_needs_supplement_approved(Variable):
    value_type = bool
    entity = Person
    default_value = True
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Care 4 Kids has approved the special needs supplement for the child"
    documentation = (
        "Enter false for a child with a disability for whom Care 4 Kids hasn't "
        "approved the special needs supplement. If nothing is entered, the "
        "model assumes the approval. The entry changes only this child's "
        "payment rate, not the child's eligibility."
    )
    reference = (
        "https://www.ctoec.org/forms-documents/c4k-transmittals-payment-calculator-c-special-needs.pdf#page=1",
        # Section 17b-749-16(b) sets the conditions for the approval.
        "https://www.ctoec.org/care-4-kids-regulations/#17b-749-16",
    )
