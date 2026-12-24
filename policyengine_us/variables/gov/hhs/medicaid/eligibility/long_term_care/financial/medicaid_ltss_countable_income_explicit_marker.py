from policyengine_us.model_api import *


class medicaid_ltss_countable_income_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for medicaid_ltss_countable_income"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal per-person explicit input marker populated from raw "
        "situation inputs for medicaid_ltss_countable_income so reformed "
        "spenddown budgets apply direct overrides only to explicitly supplied rows."
    )
