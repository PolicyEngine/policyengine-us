from policyengine_us.model_api import *


class is_permanently_and_totally_disabled(Variable):
    value_type = bool
    entity = Person
    label = "Is permanently and totally disabled"
    documentation = (
        "Whether the person has a permanent and total disability. "
        "This waives the federal qualifying child age test. Other tests, "
        "including relationship, residence and support, still apply. "
        "Use is_disabled for disability in general and is_incapable_of_self_care "
        "for inability to care for oneself. Ohio HEAP "
        "uses this person's latest yes or no through the benefit year. With "
        "no answer it uses is_disabled as a proxy. Omit a blank answer or "
        "mark a prefilled false with oh_liheap_disability_defaulted."
    )
    definition_period = YEAR


class oh_liheap_disability_defaulted(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Ohio HEAP permanent and total disability question left blank"
    documentation = (
        "Set for the year a form stores false for an unanswered permanent "
        "and total disability question. An unmarked false is a no. This "
        "marker does not carry forward to a later answer."
    )
