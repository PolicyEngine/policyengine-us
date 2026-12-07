from policyengine_us.model_api import *


class ca_medicaid_ltss_couple_countable_resources_at_application_precision_residual(
    Variable
):
    value_type = float
    entity = Person
    definition_period = MONTH
    default_value = 0
    label = "CA application-date couple resources precision residual"
    documentation = (
        "Internal float64-minus-float32 rounding residual for "
        "ca_medicaid_ltss_couple_countable_resources_at_application."
    )

    def formula(person, period, parameters):
        return person.empty_array()
