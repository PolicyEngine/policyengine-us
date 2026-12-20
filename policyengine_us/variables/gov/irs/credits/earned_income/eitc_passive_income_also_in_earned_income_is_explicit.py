from policyengine_us.model_api import *


class eitc_passive_income_also_in_earned_income_is_explicit(Variable):
    value_type = bool
    entity = Person
    label = "Passive partnership income overlap was explicitly supplied"
    documentation = (
        "Internal marker distinguishing an explicitly supplied "
        "eitc_passive_income_also_in_earned_income input (including an "
        "explicit zero) from an omitted default per person."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
