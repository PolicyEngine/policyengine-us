from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.benefit_standards._standard_for_size import (
    ga_tanf_standard_for_size,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    round_net_income,
    truncate_monthly_amount,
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
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.financial_standards
        person = spm_unit.members
        member = person("ga_tanf_is_assistance_unit_member", period)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        # Sections 1205 and 1645: child support is paid for the children in
        # the unit, so it counts when a member or an adult outside the unit
        # receives it. The income of a child outside the unit is not
        # considered.
        received = truncate_monthly_amount(person("child_support_received", period))
        child_support = spm_unit.sum(received * (member | ~is_dependent))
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
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        return where(is_enrolled, max_(child_support - gap, 0), child_support)
