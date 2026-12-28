from policyengine_us.model_api import *


class sd_cca_certified_copay(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    label = "South Dakota CCA copayment already assigned for an active certification"
    documentation = (
        "Enter the assigned fee for every month it applies. The default of "
        "-1 means the fee is unknown. Enter sd_cca_at_redetermination only "
        "for the renewal month. From the next month, set is_sd_cca_enrolled "
        "to true if granted and false otherwise."
    )
    default_value = -1
    reference = "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=52"
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        return -1
