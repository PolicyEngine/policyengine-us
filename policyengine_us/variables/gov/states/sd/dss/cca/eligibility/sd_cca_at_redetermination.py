from policyengine_us.model_api import *


class sd_cca_at_redetermination(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "South Dakota CCA at redetermination"
    documentation = (
        "The family is renewing at the end of its prior CCA certification "
        "or reapplying within one month after it ended. Set this for the "
        "determination month."
    )
    reference = "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=52"
    defined_for = StateCode.SD
