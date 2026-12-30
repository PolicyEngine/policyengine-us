from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    dependent_care,
    outside_case,
)


class mt_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Montana Temporary Assistance for Needy Families (TANF) dependent care deduction"
    unit = USD
    definition_period = MONTH
    # PDF pages 1-2
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=1"
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        outside, _ = outside_case(spm_unit.members, period, parameters)
        return dependent_care(spm_unit, period, parameters, outside)
