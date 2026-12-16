from policyengine_us.model_api import *


class ct_c4k_provider_charge(Variable):
    value_type = float
    default_value = -1
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Provider's actual Care 4 Kids charge for the child"
    documentation = (
        "Enter the monthly invoice for the service month, or enter the weekly "
        "charge and set ct_c4k_provider_charge_is_weekly. "
        "The default -1 indicates an unreported charge."
    )
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-15"
