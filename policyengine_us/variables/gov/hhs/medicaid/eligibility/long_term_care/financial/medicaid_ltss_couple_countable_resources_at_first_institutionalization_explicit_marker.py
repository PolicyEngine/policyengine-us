from policyengine_us.model_api import *


class medicaid_ltss_couple_countable_resources_at_first_institutionalization_explicit_marker(
    Variable
):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid LTSS first-institutionalization snapshot explicit input marker"
    documentation = (
        "Internal marker populated during situation preprocessing, axes expansion, "
        "and set_input to distinguish explicit per-person "
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization "
        "entries (including explicit $0) from omitted periods padded with 0."
    )
    default_value = False
