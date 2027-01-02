from policyengine_us.model_api import *


class nc_scca_has_cps_referral(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Has an NC SCCA referral for in-home Child Protective Services"
    documentation = "The child receives county Child Protective Services and a written referral establishes that child care is necessary for the child to remain at home."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=14"
