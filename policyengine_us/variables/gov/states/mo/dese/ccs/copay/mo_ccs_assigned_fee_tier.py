from policyengine_us.model_api import *


class mo_ccs_assigned_fee_tier(Variable):
    value_type = int
    entity = SPMUnit
    label = "Missouri Child Care Subsidy assigned sliding fee tier"
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MO
    default_value = -1
    documentation = (
        "Sliding fee tier assigned to an enrolled family. Tier 0 is the annual "
        "minimum, 1–7 are traditional care and 8–10 are transitional care. "
        "The assignment carries forward until replaced. Set -1 (the default) "
        "to calculate a new fee at renewal or adjustment."
    )
    reference = "https://dese.mo.gov/childhood/child-care-subsidy/child-care-subsidy-rates-and-sliding-fees"
