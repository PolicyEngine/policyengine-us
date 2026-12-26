from policyengine_us.model_api import *


class nm_medicaid_ltss_prior_csra_award_explicit_marker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "New Mexico Medicaid LTSS prior CSRA award explicit input marker"
    documentation = (
        "Internal marker populated during situation preprocessing, axes expansion, "
        "and set_input to distinguish explicit per-person "
        "nm_medicaid_ltss_prior_csra_award entries (including explicit -1 resets) "
        "from omitted periods padded with the default sentinel -1."
    )
    default_value = False
