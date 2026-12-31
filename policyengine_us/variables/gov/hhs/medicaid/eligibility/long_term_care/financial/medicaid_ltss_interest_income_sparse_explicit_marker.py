from policyengine_us.model_api import *


class medicaid_ltss_interest_income_sparse_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS monthly interest income sparse explicit marker"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal per-person marker indicating whether "
        "medicaid_ltss_interest_income was explicitly supplied for this person "
        "in this month, isolating PA/VA annual interest exclusion shortcuts per person."
    )

    def formula(person, period, parameters):
        return False
