from policyengine_us.model_api import *


class medicaid_ltss_marital_separation_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for Medicaid LTSS marital separation month"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set True for persons and months where "
        "medicaid_ltss_is_month_of_marital_separation was explicitly supplied "
        "so sparse overrides on one couple never pad another couple with "
        "default_value=False and bypass the institutional-admission fallback."
    )

    def formula(person, period, parameters):
        return False
