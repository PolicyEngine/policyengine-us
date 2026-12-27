from policyengine_us.model_api import *


class medicaid_ltss_gross_unearned_income_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for direct Medicaid LTSS gross unearned income"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set True for persons and months where "
        "medicaid_ltss_gross_unearned_income was explicitly supplied so "
        "imputed annual interest or dividends are never deducted from a direct "
        "monthly gross income override that excludes them."
    )

    def formula(person, period, parameters):
        return False
