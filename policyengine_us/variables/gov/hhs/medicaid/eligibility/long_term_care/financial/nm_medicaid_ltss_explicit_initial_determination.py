from policyengine_us.model_api import *


class nm_medicaid_ltss_explicit_initial_determination(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "New Mexico Medicaid LTSS explicit initial determination marker"
    documentation = (
        "Internal marker populated during situation preprocessing to distinguish "
        "explicit per-person medicaid_ltss_is_initial_eligibility_determination "
        "entries (1 = explicitly True, -1 = explicitly False) from omitted periods "
        "padded with the default True (0), preserving per-person isolation across "
        "SimulationBuilder, axes expansion, and multi-household simulations."
    )
    default_value = 0
