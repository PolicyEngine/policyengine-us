from policyengine_us.model_api import *


class wy_power_nonexempt_parcel_equities(Variable):
    value_type = str
    entity = SPMUnit
    label = "Wyoming POWER nonexempt real estate equity by parcel"
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.WY
    default_value = ""
    reference = "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/"  # §§801, 802, 806
    documentation = (
        "Report a JSON string such as [6000, -2000] with one signed USD amount "
        "per nonexempt parcel available to the assistance unit on the first "
        "day of the month. Include applicable spouse and parent assets and "
        "exclude the occupied home and connected land. For each parcel, subtract "
        "its own legal encumbrances from the average of two fair-market-value "
        "appraisals or estimates. An empty array reports no parcels. For months "
        "without a parcel report, the resource test uses precomputed equity."
    )
