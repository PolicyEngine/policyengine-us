from policyengine_us.model_api import *


class tn_ff_reported_nonexempt_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First reported nonexempt real estate equity"
    documentation = (
        "Report this unit's equity after liens and exclusions, including rentals once. "
        "Report zero for fully excluded property. "
        "In shared housing report each owner's share. "
        "Otherwise the model uses separate rental and other real estate balances for a single-unit household. "
        "Use -1 for an omitted report."
    )
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.TN
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=6"
