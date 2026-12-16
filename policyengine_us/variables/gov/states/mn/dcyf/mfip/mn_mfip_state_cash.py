from policyengine_us.model_api import *


class mn_mfip_state_cash(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP cash received outside the federal TANF total"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1"

    def formula(spm_unit, period, parameters):
        if parameters(period).gov.hhs.tanf.abolish_tanf:
            return 0
        total_cash = add(spm_unit, period, ["mn_mfip"])
        federal_cash = spm_unit("mn_mfip_federal_cash", period)
        takes_up = spm_unit("takes_up_tanf_if_eligible", period)
        return max_(total_cash - federal_cash, 0) * takes_up
