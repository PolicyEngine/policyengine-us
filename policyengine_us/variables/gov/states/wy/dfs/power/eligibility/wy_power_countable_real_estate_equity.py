from policyengine_us.model_api import *


class wy_power_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER countable real estate equity"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.WY
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=26",  # W.S. 42-2-202(d)(v)
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/",  # §§801, 802, 806
    )
    documentation = (
        "Sum the positive equity of each nonexempt parcel available to the "
        "assistance unit on the first day of the month, including applicable "
        "spouse and parent assets. For each parcel, subtract its own legal "
        "encumbrances from the average of two fair-market-value appraisals or "
        "estimates. Exclude the occupied home and connected land."
    )
