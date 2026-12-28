from policyengine_us.model_api import *


class sc_ssi_state_supplement_facility_has_agreement(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Lives in a care home that has an agreement with South Carolina"
    documentation = (
        "Whether the person's community residential care facility has signed a "
        "Facility Participation Agreement for South Carolina's Optional State "
        "Supplementation. True, the default, also means that nothing is known. "
        "Enter false for a resident of a home without an agreement."
    )
    default_value = True
    defined_for = StateCode.SC
    # S.C. Code Regs. 126-920(A)(6)
    reference = "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29"
