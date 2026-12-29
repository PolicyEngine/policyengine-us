from policyengine_us.model_api import *


class nh_ssp_alimony_is_verified(Variable):
    value_type = bool
    entity = Person
    label = "New Hampshire ANB verified court-ordered alimony"
    definition_period = YEAR
    defined_for = StateCode.NH
    default_value = False
    reference = "https://gc.nh.gov/rules/state_agencies/he-w600.html"
    documentation = (
        "The parent's alimony expense is verified court-ordered support under "
        "He-W 652.03(f)(2)(a) and 606.74(a)(1)-(2). Leave false for a private "
        "agreement or when the basis for the payment is unknown."
    )
