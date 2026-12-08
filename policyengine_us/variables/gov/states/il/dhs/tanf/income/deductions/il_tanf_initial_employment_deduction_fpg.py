from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)


class il_tanf_initial_employment_deduction_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Illinois TANF federal poverty guidelines for the initial employment deduction"
    )
    definition_period = MONTH
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        n = spm_unit("il_tanf_assistance_unit_size", period)
        state_group = spm_unit.household("state_group_str", period)
        return il_tanf_monthly_fpg(period, parameters, n, state_group, 3)
