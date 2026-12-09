from policyengine_us.model_api import *


class medicaid_ltss_irwe_nonrecurring_business_expenses_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Float64 precision residual for nonrecurring IRWE business expenses"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 residual companion populated from "
        "raw inputs for medicaid_ltss_irwe_nonrecurring_business_expenses so "
        "high-magnitude IRWE subtractions preserve exact cent precision."
    )
