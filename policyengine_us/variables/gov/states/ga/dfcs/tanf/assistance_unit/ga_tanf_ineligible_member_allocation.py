from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.assistance_unit._allocation import (
    ga_tanf_allocation,
)


class ga_tanf_ineligible_member_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF allocation to an ineligible spouse or child"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1626/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1630/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1635/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        income = spm_unit.members("ga_tanf_member_income_before_allocation", period)
        return ga_tanf_allocation(spm_unit, period, parameters, income)
