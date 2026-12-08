from policyengine_us.model_api import *


class md_medicaid_ltss_d2f_medical_expenses_precision_residual(Variable):
    value_type = float
    entity = Person
    label = (
        "Maryland Medicaid LTSS COMAR .10D(2)(f) medical expenses precision residual"
    )
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual captured "
        "automatically when md_medicaid_ltss_d2f_medical_expenses is supplied "
        "so cent-exact COMAR 10.09.24.10D(6) ties above $131,072 are preserved."
    )

    def formula(person, period, parameters):
        return 0
