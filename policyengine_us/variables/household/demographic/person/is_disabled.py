from policyengine_us.model_api import *


class is_disabled(Variable):
    value_type = bool
    entity = Person
    label = "Is disabled"
    documentation = (
        "Whether the person has a disability. This general answer alone "
        "doesn't waive the federal qualifying child age test. Record "
        "permanent and total disability in is_permanently_and_totally_disabled "
        "and inability to care for oneself in is_incapable_of_self_care."
    )
    definition_period = YEAR
