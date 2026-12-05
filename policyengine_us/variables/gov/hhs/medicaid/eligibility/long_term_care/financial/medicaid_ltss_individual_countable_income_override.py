from policyengine_us.model_api import *


class medicaid_ltss_individual_countable_income_override(Variable):
    value_type = float
    entity = Person
    label = "Internal sparse override for LTSS individual countable income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Internal carrier for sparse per-person "
        "medicaid_ltss_individual_countable_income inputs so overriding one "
        "person does not suppress the derived formula for other people in a "
        "mixed simulation. Default -1 means no explicit override was supplied."
    )

    def formula(person, period, parameters):
        return -1
