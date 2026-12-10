from policyengine_us.model_api import *


class head_start_age_at_public_school_cutoff(Variable):
    value_type = float
    entity = Person
    label = "Child's age at the Head Start Preschool community's public school cutoff"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Optional age in years on the public school eligibility cutoff date in "
        "the community where the Head Start Preschool program is located. "
        "A value of -1 indicates the age at the cutoff is unavailable."
    )
    reference = (
        "https://www.ecfr.gov/current/title-45/section-1302.12#p-1302.12(b)(2)(i)"
    )
