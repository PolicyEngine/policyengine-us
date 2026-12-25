from policyengine_us.model_api import *


class ct_tfa_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Total vehicle equity owned by the Connecticut TFA assistance unit"
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    default_value = -1
    documentation = (
        "Sum each vehicle's positive equity owned by the assistance unit after "
        "secured vehicle debt, including separately exempt self-support vehicles. "
        "Use zero for an underwater vehicle. The default "
        "of -1 uses annual household vehicle equity when the SPM unit occupies "
        "the whole household. Each unit in a multi-unit household defaults to "
        "zero vehicle equity. Report each unit's equity separately. Monthly "
        "vehicle details, including disability transport, also apply to the "
        "annual household fallback."
    )
