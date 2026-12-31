from policyengine_us.model_api import *


class medicaid_ltss_countable_income_override(Variable):
    value_type = float
    entity = Person
    label = "Internal explicit override for Medicaid LTSS countable income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Internal carrier for explicit per-person medicaid_ltss_countable_income "
        "overrides so sparse inputs in mixed-person simulations override only "
        "the specified rows without zeroing calculated countable income for "
        "other rows. Default -1 means no explicit override was supplied."
    )

    def formula(person, period, parameters):
        return -1
