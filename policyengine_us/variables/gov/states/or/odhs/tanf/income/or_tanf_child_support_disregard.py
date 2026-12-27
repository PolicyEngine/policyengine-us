from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import (
    or_tanf_support_transfer,
    or_tanf_support_child,
)


class or_tanf_child_support_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF child support disregard"
    unit = USD
    definition_period = MONTH
    reference = "https://oregon.public.law/rules/oar_461-145-0080"
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        person = spm_unit.members
        counts = person("or_tanf_need_group_member", period)
        child_support_received = spm_unit.sum(
            (
                person("child_support_received", period)
                + or_tanf_support_transfer(person, period, parameters)
            )
            * counts
        )
        is_child = person("age", period.this_year) < p.age_threshold.minor_child
        if period.start.date >= date(2017, 4, 1):
            is_child = where(
                person.spm_unit("or_tanf_child_support_unsettled", period.this_year),
                is_child,
                or_tanf_support_child(person, period, parameters),
            )
        num_children = spm_unit.sum(is_child)
        disregard = p.income.child_support_disregard
        max_disregard_by_children = num_children * disregard.per_child
        max_disregard = min_(max_disregard_by_children, disregard.max)
        return min_(child_support_received, max_disregard)
