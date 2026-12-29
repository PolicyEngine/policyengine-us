from policyengine_us.model_api import *


class wv_works_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Reported countable real estate equity for West Virginia WORKS"
    documentation = (
        "The assistance unit's available non-homestead equity, including "
        "rentals, after exclusions. Enter zero for no countable interest. "
        "Leave unset (-1) to estimate an equal share of household equity."
    )
    definition_period = YEAR
    quantity_type = STOCK
    unit = USD
    default_value = -1
    defined_for = StateCode.WV
    reference = (
        # WV Income Maintenance Manual §§5.3.3–5.3.4 and §5.5.39.
        "https://bfa.wv.gov/media/40020/download?inline=#page=732",
        "https://bfa.wv.gov/media/40020/download?inline=#page=764",
    )
