from policyengine_us.model_api import *


class me_tanf_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable real estate equity"
    documentation = (
        "The family's share of equity in accessible, nonexempt real estate. "
        "Supply a nonnegative amount for each family in a shared household. If omitted "
        "for a single-family household, reported non-homestead household "
        "equity estimates the family's countable amount."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -1
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=2"
    defined_for = StateCode.ME
