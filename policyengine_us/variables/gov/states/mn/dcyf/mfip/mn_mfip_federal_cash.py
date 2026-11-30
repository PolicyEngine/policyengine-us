from policyengine_us.model_api import *


class mn_mfip_federal_cash(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP cash included in the TANF total"
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        federally_qualified = spm_unit.any(
            spm_unit.members("is_citizen_or_legal_immigrant", period)
        )
        return where(federally_qualified, add(spm_unit, period, ["mn_mfip"]), 0)
