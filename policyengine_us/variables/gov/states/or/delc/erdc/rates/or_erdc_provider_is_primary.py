from policyengine_us.model_api import *


class or_erdc_provider_is_primary(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Child's provider is the primary provider on the Oregon ERDC case"
    # The model holds one provider for each child, and a child's only provider
    # is the primary one.
    default_value = True
    defined_for = StateCode.OR
    reference = (
        # January 2027 edition, PDF page 453
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=453"
    )
