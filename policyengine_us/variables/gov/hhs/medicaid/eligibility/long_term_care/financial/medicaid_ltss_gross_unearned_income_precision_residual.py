from policyengine_us.model_api import *


class medicaid_ltss_gross_unearned_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS direct gross unearned income precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal float64-minus-float32 precision residual captured for direct "
        "medicaid_ltss_gross_unearned_income inputs, isolated from "
        "medicaid_ltss_gross_unearned_income_override_precision_residual so an "
        "unused override residual cannot leak onto a direct gross input under "
        "an active reform."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396p#d_4_B"
