from policyengine_us.model_api import *


class tanf_grant_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "TANF grant withheld below the payment minimum"
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)"

    def formula_2019_06_01(spm_unit, period, parameters):
        p = parameters(period).gov.hhs.tanf
        if p.abolish_tanf:
            return False
        return add(spm_unit, period, p.cash.withheld_grants) > 0
