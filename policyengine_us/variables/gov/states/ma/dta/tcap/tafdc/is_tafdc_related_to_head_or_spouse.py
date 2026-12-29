from policyengine_us.model_api import *


class is_tafdc_related_to_head_or_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Person is related to the head or spouse under the TAFDC regulations"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-310"
    documentation = (
        "Both TAFDC and EAEDC use the relationship in 106 CMR 703.310(A)(1). "
        "Enter true for a first cousin once removed and false for a second "
        "or third cousin."
    )
    default_value = True
