from policyengine_us.model_api import *


class ct_tfa_highest_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Highest equity in one vehicle owned by the Connecticut TFA assistance unit"
    documentation = (
        "Report the largest nonnegative equity in any one vehicle owned by the "
        "assistance unit after omitting separately exempt self-support vehicles. "
        "A value of -1 treats the remaining equity as equity in one vehicle."
    )
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    default_value = -1
