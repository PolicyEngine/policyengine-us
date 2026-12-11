from policyengine_us.model_api import *


class ct_c4k_provider_town(Variable):
    value_type = str
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    default_value = ""
    label = "Connecticut Care 4 Kids provider town"
    documentation = (
        "Connecticut town where the child receives care, or the family's "
        "Connecticut town for an approved out-of-state provider. Leave "
        "blank if unavailable."
    )
    reference = "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749_HTML/"
