from policyengine_us.model_api import *


class id_tafi_child_only_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Child included in an Idaho TAFI child-only application"
    documentation = (
        "Mark each applying child to restrict the annual cash fallback to "
        "those children. Otherwise the full SPM unit applies."
    )
    definition_period = MONTH
    reference = "https://healthandwelfare.idaho.gov/services-programs/financial-assistance/tafi-assistance-caretakers"
