from policyengine_us.model_api import *


class sd_cca_at_redetermination(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "South Dakota CCA at redetermination"
    documentation = (
        "The family is renewing at the end of its prior CCA certification "
        "or reapplying within one month after it ended. Enter the renewal only "
        "for that month. From the next month, set is_sd_cca_enrolled to true "
        "if granted and false otherwise. Enter sd_cca_certified_copay for "
        "each month the assigned fee applies."
    )
    reference = "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=52"
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        return False
