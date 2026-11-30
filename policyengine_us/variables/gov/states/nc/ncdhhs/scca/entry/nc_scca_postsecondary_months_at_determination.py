from policyengine_us.model_api import *


class nc_scca_postsecondary_months_at_determination(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Months of postsecondary education at the NC SCCA eligibility determination"
    documentation = "Completed months of enrollment counted by the agency when it last determined education eligibility. The previous determination remains in use through the current certification when the clock expires mid-certification."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=10"
