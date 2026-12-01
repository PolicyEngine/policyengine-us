from policyengine_us.model_api import *


class ct_c4k_provider_charge_is_weekly(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "The child's Care 4 Kids provider charges a weekly amount"
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-15"
