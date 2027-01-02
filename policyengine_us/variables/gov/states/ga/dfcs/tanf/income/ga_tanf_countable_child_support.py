from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.benefit_standards._standard_for_size import (
    ga_tanf_standard_for_size,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    round_net_income,
    truncate_monthly_amount,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import is_enrolled


class ga_tanf_countable_child_support(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF child support counted in the income tests"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1645/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1530/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1335/",
        "https://law.georgia.gov/opinions/2008-2-0",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        is_child = person("ga_tanf_is_child", period)
        # Current support belongs to the child. For payments reported on
        # an adult, assume the support is for a child in the unit if one
        # exists. Section 1335 excludes the income of a child receiving SSI.
        has_child_in_unit = person.spm_unit.any(member & is_child)
        counts = where(is_child, member, has_child_in_unit)
        received = truncate_monthly_amount(person("child_support_received", period))
        child_support = spm_unit.sum(received * counts)
        # Section 1645: the Gap is the standard of need minus the family
        # maximum, minus net countable income. An unborn child is left out
        # of the unit size for both standards. Section 1605 rounds net
        # countable income to the nearest dollar, with 50 cents rounded up.
        unit_size = spm_unit("ga_tanf_assistance_unit_size", period)
        unborn = spm_unit("ga_tanf_unborn_children_in_unit", period)
        gap_size = unit_size - unborn
        standard_of_need = ga_tanf_standard_for_size(
            p.standard_of_need, p.max_table_size, gap_size
        )
        family_maximum = ga_tanf_standard_for_size(
            p.family_maximum, p.max_table_size, gap_size
        )
        net_income = round_net_income(spm_unit("ga_tanf_countable_income", period))
        gap = max_(standard_of_need - family_maximum - net_income, 0)
        # Section 1645 and Chart 1530.1: an applicant's child support counts
        # in full. For an enrolled family, child support up to the Gap is a
        # Gap payment and is excluded; the amount above the Gap counts.
        enrolled = is_enrolled(spm_unit, period)
        return where(enrolled, max_(child_support - gap, 0), child_support)
