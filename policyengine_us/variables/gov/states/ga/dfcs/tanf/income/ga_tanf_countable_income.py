from policyengine_us.model_api import *


class ga_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1615/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1626/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1635/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        income = add(spm_unit, period, ["ga_tanf_member_income_before_allocation"])
        allocation = spm_unit("ga_tanf_ineligible_member_allocation", period)
        deemed = spm_unit("ga_tanf_deemed_income", period)
        return max_(income - allocation, 0) + deemed
