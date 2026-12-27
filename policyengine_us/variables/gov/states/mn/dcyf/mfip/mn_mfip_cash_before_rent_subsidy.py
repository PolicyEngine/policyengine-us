from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import mfip_grant


class mn_mfip_cash_before_rent_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP cash before a rent subsidy counts"
    unit = USD
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2"
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        food = spm_unit("mn_mfip_food_portion", period)
        return max_(mfip_grant(spm_unit, period, parameters) - food, 0)
