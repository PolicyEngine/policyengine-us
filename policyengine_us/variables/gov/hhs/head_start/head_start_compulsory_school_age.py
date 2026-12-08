from policyengine_us.model_api import *


class head_start_compulsory_school_age(Variable):
    value_type = float
    entity = Person
    label = "Compulsory school attendance age applicable to the Head Start child"
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Optional age in years at which the child is required to attend school. "
        "Supply the age that applies to the child under local attendance rules. "
        "A value of -1 uses PolicyEngine's existing age range approximation."
    )
    reference = (
        "https://www.ecfr.gov/current/title-45/section-1302.12#p-1302.12(b)(2)(ii)"
    )
