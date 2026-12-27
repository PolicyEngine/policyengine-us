from policyengine_us.model_api import *
from policyengine_us.tools.or_tanf_standards import (
    or_tanf_support_transfer,
    or_tanf_support_child,
)


class or_tanf_child_support_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "Oregon TANF child support disregard for each person"
    documentation = (
        "The person's part of the unit's child support disregard. Support "
        "recorded for a child uses that child's own disregard first. What is "
        "left covers the rest of the support in proportion."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0080"
    )
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        counts = person("or_tanf_need_group_member", period)
        support = (
            person("child_support_received", period)
            + or_tanf_support_transfer(person, period, parameters)
        ) * counts
        is_child = person("age", period.this_year) < p.age_threshold.minor_child
        if period.start.date >= date(2017, 4, 1):
            is_child = where(
                person.spm_unit("or_tanf_child_support_unsettled", period.this_year),
                is_child,
                or_tanf_support_child(person, period, parameters),
            )
        unit_disregard = person.spm_unit("or_tanf_child_support_disregard", period)

        def share_out(total, weights):
            unit_weights = person.spm_unit.sum(weights)
            return total * weights / where(unit_weights > 0, unit_weights, 1)

        own = min_(support, p.income.child_support_disregard.per_child) * is_child
        own_total = min_(person.spm_unit.sum(own), unit_disregard)
        own_disregard = share_out(own_total, own)
        rest = share_out(unit_disregard - own_total, support - own_disregard)
        return own_disregard + rest
