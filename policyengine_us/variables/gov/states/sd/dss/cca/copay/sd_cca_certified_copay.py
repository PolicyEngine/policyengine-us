from policyengine_us.model_api import *


class sd_cca_certified_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "South Dakota CCA copayment already assigned for an active certification"
    documentation = (
        "Enter the family's most recently assigned monthly copayment during "
        "the same active certification. The default of -1 indicates that "
        "the assigned amount is unavailable."
    )
    default_value = -1
    reference = "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=52"
    defined_for = StateCode.SD
