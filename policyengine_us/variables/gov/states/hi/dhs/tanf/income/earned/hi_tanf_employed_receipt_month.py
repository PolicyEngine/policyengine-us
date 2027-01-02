from policyengine_us.model_api import *


class hi_tanf_employed_receipt_month(Variable):
    value_type = int
    entity = SPMUnit
    label = "Hawaii TANF employed benefit month"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=37",
    )
    defined_for = StateCode.HI
    documentation = "Current employed benefit month, counting prior months of employed TANF receipt. Defaults to month one."
    default_value = 1
