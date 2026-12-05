from policyengine_us.model_api import *


class nc_medicaid_ltss_unmet_medical_needs_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Medicaid LTSS Step II unmet medical needs float64 precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal companion residual (exact float64 minus float32) preserving "
        "exact cent-level precision for large North Carolina Step II unmet "
        "medical needs inputs above $131,072."
    )

    def formula(person, period, parameters):
        return 0
