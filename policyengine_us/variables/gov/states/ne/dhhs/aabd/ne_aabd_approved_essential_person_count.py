from policyengine_us.model_api import *


class ne_aabd_approved_essential_person_count(Variable):
    value_type = int
    entity = Person
    label = "Nebraska AABD approved essential person count"
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129"
    documentation = (
        "Enter on the independently living AABD client the number of co-residents "
        "approved as essential persons in the client's budget. Defaults to zero. "
        "Use the budget income, resources and shelter inputs for amounts that "
        "cannot be determined from the approved count and household inputs."
    )
