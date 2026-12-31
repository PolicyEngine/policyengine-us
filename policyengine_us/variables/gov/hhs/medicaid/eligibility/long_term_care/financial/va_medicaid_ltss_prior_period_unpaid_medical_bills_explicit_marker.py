from policyengine_us.model_api import *


class va_medicaid_ltss_prior_period_unpaid_medical_bills_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = (
        "Virginia Medicaid LTSS prior-period unpaid medical bills explicit input marker"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker populated during situation preprocessing, axes expansion, "
        "and set_input so va_medicaid_ltss_prior_period_unpaid_medical_bills "
        "applies only in months where explicitly supplied (no carry-forward)."
    )
