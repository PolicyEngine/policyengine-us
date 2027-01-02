from policyengine_us.model_api import *


class nc_scca_has_work_first_referral(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Has an approved NC SCCA Work First referral"
    documentation = "The written referral establishes that this adult needs child care for an approved employment or training plan."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=8"
