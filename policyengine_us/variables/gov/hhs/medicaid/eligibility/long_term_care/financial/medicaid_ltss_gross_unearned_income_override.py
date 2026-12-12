from policyengine_us.model_api import *


class medicaid_ltss_gross_unearned_income_override(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS sparse direct gross unearned income override"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Internal sparse per-person override populated from direct "
        "medicaid_ltss_gross_unearned_income inputs during situation "
        "preprocessing so supplying a direct monthly gross unearned override "
        "for one person never zero-pads unrelated people in the same simulation."
    )

    def formula(person, period, parameters):
        return -1
