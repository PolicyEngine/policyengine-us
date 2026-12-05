from policyengine_us.model_api import *


class medicaid_ltss_incurred_facility_care_expenses_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Internal float64 precision residual for incurred facility care expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = (
        "Internal float64-minus-float32 precision residual for "
        "medicaid_ltss_incurred_facility_care_expenses so cent-exact "
        "spenddown boundaries above $131,072 are preserved."
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
