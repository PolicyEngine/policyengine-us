from policyengine_us.model_api import *


class medicaid_ltss_monthly_age_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS monthly_age explicitly supplied marker"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker tracking per-row explicit monthly_age inputs so "
        "zero-month infants are distinguished from omitted monthly_age rows "
        "with annual age=40 across simulation construction, runtime set_input, "
        "and Core dump_simulation/restore_simulation even without external "
        "sidecar files."
    )
