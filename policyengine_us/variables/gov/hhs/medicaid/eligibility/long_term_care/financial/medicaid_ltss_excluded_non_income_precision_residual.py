from policyengine_us.model_api import *


class medicaid_ltss_excluded_non_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS excluded non-income float64 precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal companion variable storing the float64-minus-float32 "
        "rounding residual of medicaid_ltss_excluded_non_income so large "
        "federal statutory exclusions (> $131,072) retain exact cent precision "
        "at 300% special-income and medically needy boundaries. Resets to 0 "
        "in unspecified months so a single-month residual never carries forward."
    )

    def formula(person, period, parameters):
        return 0
