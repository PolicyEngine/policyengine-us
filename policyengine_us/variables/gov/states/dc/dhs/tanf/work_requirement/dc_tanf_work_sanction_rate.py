from policyengine_us.model_api import *


class dc_tanf_work_sanction_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC TANF work sanction rate"
    unit = "/1"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19f",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.18",
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
    )

    def formula(spm_unit, period, parameters):
        sanctioned = spm_unit("dc_tanf_work_sanction", period)
        rate = parameters(period).gov.states.dc.dhs.tanf.work_requirement.sanction.rate
        return where(sanctioned, rate, 0)
