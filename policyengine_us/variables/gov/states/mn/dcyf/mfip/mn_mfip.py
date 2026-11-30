from policyengine_us.model_api import *


class mn_mfip(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP"
    unit = USD
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2"
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        combined_payment = spm_unit("mn_mfip_combined_payment", period)
        food = spm_unit("mn_mfip_food_portion", period)
        # The separate SNAP model handles food assistance.
        return max_(combined_payment - food, 0)
