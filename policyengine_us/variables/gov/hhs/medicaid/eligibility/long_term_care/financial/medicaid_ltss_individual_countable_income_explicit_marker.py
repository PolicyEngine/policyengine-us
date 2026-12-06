from policyengine_us.model_api import *


class medicaid_ltss_individual_countable_income_explicit_marker(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid LTSS individual countable income explicitly supplied marker"
    documentation = (
        "Internal per-person marker recording whether "
        "medicaid_ltss_individual_countable_income was explicitly supplied for the month."
    )
    default_value = False
