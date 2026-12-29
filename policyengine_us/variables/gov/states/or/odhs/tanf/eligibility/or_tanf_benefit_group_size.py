from policyengine_us.model_api import *


class or_tanf_benefit_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Oregon TANF benefit group size"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0750"
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        member = spm_unit.members("or_tanf_benefit_group_member", period)
        return max_(size - spm_unit.sum(~member), 0)
