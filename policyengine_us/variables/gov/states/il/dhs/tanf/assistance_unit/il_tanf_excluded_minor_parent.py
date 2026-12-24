from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class il_tanf_excluded_minor_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minor parent living with their child's other parent, not a dependent child for Illinois TANF"
    documentation = (
        "PM 04-01-02-a doesn't treat a minor parent as a dependent child when "
        "the child's other legal parent lives in the home. The model sees this "
        "only when the child's parent_1_id and parent_2_id name two people in "
        "the household. It doesn't build the minor parents' own case, and "
        "their child stays in this unit like any other dependent."
    )
    reference = "https://www.dhs.state.il.us/page.aspx?item=13484"  # PM 04-01-02-a
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.age_threshold
        minor = person("age_in_month", period) < p.minor_child
        dependent = person("is_tax_unit_dependent", period)
        first, second = co_resident_parent_indices(person, period)
        lives_with_both_parents = (first >= 0) & (second >= 0)
        has_child_with_other_parent = (
            linked_child_count(person, period, lives_with_both_parents) > 0
        )
        return minor & dependent & has_child_with_other_parent
