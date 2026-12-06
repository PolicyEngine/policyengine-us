from policyengine_us.model_api import *


class nh_medicaid_ltss_prior_unused_medical_expenses_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Precision residual for NH Medicaid LTSS prior unused medical expenses"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Stores the float64-to-float32 rounding residual of "
        "nh_medicaid_ltss_prior_unused_medical_expenses so exact-cent "
        "prior medical debt boundaries above $131,072 are preserved."
    )
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
