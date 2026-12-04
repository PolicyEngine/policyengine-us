from policyengine_us.model_api import *


class medicaid_ltss_gross_earned_income_override(Variable):
    value_type = float
    entity = Person
    label = "Per-person override for Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Internal per-person override populated from sparse direct "
        "medicaid_ltss_gross_earned_income inputs so one household's direct "
        "gross override does not zero out another household's derived gross "
        "earned income. Defaults to -1 (use derived formula); a monthly "
        "formula resets unspecified months to -1."
    )

    def formula(person, period, parameters):
        return -1
