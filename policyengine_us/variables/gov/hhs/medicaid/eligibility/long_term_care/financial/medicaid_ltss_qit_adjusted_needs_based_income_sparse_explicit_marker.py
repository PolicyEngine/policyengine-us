from policyengine_us.model_api import *


class medicaid_ltss_qit_adjusted_needs_based_income_sparse_explicit_marker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid LTSS QIT-adjusted needs-based income sparse explicit input marker"
    documentation = (
        "Internal marker populated during situation preprocessing, axes expansion, "
        "and set_input to preserve per-person sparse override isolation across "
        "branches, clones, and dump/restore."
    )
    default_value = False
