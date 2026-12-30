from policyengine_us.model_api import *


class is_disabled(Variable):
    value_type = bool
    entity = Person
    label = "Is disabled"
    documentation = (
        "Whether the person has a disability in the general sense that many "
        "programs use. It doesn't stand for a permanent and total disability. "
        "For a grown child, brother or sister with income of their own, "
        "federal credits read is_permanently_and_totally_disabled instead."
    )
    definition_period = YEAR
