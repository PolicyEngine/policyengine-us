from policyengine_us.model_api import *


class medicaid_ltss_mmmna_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS MMMNA explicitly supplied"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set automatically when medicaid_ltss_mmmna is "
        "explicitly supplied for a person-month so mixed-batch reformed "
        "MMMNA formulas are not suppressed for non-overridden rows."
    )

    def formula(person, period, parameters):
        return False
