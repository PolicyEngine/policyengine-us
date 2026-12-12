from policyengine_us.model_api import *


class nc_scca_cps_certification_continues(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "NC SCCA care continues after the in-home CPS referral closes"
    documentation = "Set for a service month covered by the existing certification after the referral ends, when the child remains at home and the recipient wishes to continue care."
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=16",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-11-BLACK-CN-26-06.pdf#page=17",
    )
