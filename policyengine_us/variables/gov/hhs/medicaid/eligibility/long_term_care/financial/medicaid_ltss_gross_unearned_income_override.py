from policyengine_us.model_api import *


class medicaid_ltss_gross_unearned_income_override(Variable):
    value_type = float
    entity = Person
    label = "Per-person override for Medicaid LTSS gross monthly unearned income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Internal per-person override populated from sparse direct "
        "medicaid_ltss_gross_unearned_income inputs so one household's direct "
        "gross override does not zero out another household's derived gross "
        "unearned income. Defaults to -1 (use derived formula); a monthly "
        "formula resets unspecified months to -1."
    )

    def formula(person, period, parameters):
        return -1
