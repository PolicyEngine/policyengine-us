from policyengine_us.model_api import *


class id_tafi_child_only_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Child included in an Idaho TAFI child-only application"
    documentation = (
        "Mark each child the relative applies for. From July 2021, only "
        "these children can qualify the family and only their cash counts. "
        "Enter their property in id_tafi_countable_real_estate_equity and "
        "their foster care payments in id_tafi_receives_foster_care_payment. "
        "Blank entries mean none. If no child is marked, the full SPM unit applies."
    )
    definition_period = MONTH
    reference = "https://healthandwelfare.idaho.gov/services-programs/financial-assistance/tafi-assistance-caretakers"
