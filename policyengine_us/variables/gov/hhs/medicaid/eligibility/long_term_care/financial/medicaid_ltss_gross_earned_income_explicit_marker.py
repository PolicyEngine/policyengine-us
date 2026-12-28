from policyengine_us.model_api import *


class medicaid_ltss_gross_earned_income_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS gross earned income explicit input marker"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal per-person marker indicating whether "
        "medicaid_ltss_gross_earned_income was explicitly supplied for this "
        "person in this month so SGA and income-budget fallbacks isolate "
        "direct monthly overrides per person."
    )

    def formula(person, period, parameters):
        return False
