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
        "the child's other legal parent lives in the home. PM 04-01-02 gives the "
        "two parents and their child a filing unit of their own, so a minor "
        "parent is left out only as a dependent in somebody else's unit. The "
        "minor stays when the child's other parent is the head or spouse of the "
        "minor's own tax unit, or when that tax unit has no head: the parents are "
        "then the case. The model sees the parents only when the child's "
        "parent_1_id and parent_2_id name two people in the household. Limit: "
        "WAG 04-01-02, example 5, moves the minor parent and the baby to a case "
        "with the other parent if that case is financially eligible. The model "
        "doesn't build that case, and it keeps the baby in this unit like any "
        "other dependent, so this unit's grant can be too high."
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
        # The parents are the case, not somebody's dependents, when the other
        # parent is the head or spouse of the minor's own tax unit.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        same_tax_unit = tax_unit[first] == tax_unit[second]
        shared_unit = lives_with_both_parents & same_tax_unit
        # Rows of the parents whose child's other parent leads their tax unit.
        partners_of_lead = np.concatenate(
            (
                first[shared_unit & head_or_spouse[second]],
                second[shared_unit & head_or_spouse[first]],
            )
        )
        other_parent_leads = np.bincount(partners_of_lead, minlength=person.count) > 0
        has_head = person.tax_unit.any(person("is_tax_unit_head", period))
        in_own_case = other_parent_leads | ~has_head
        return minor & dependent & has_child_with_other_parent & ~in_own_case
