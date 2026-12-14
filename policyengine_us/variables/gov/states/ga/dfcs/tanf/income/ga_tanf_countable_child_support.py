from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    round_net_income,
)


class ga_tanf_countable_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF child support counted in the income tests"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1645/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1530/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        child_support = add(spm_unit, period, ["child_support_received"])
        # Section 1645 computes the Gap before counting child support.
        net_income = round_net_income(spm_unit("ga_tanf_countable_income", period))
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        family_maximum = spm_unit("ga_tanf_family_maximum", period)
        gap = max_(standard_of_need - family_maximum - net_income, 0)
        # Section 1645 and Chart 1530.1: an applicant's child support counts
        # in full. For an enrolled family, child support up to the Gap is a
        # Gap payment and is excluded; the amount above the Gap counts.
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        return where(is_enrolled, max_(child_support - gap, 0), child_support)
