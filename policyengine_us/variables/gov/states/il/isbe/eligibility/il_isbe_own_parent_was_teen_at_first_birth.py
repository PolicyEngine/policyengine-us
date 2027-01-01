from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values
from policyengine_us.variables.gov.states.il.isbe.eligibility.il_isbe_was_teen_parent_at_first_birth import (
    teens_at_first_birth,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


class il_isbe_own_parent_was_teen_at_first_birth(Variable):
    value_type = bool
    entity = Person
    label = "Own parent was a teen at birth of first child"
    definition_period = YEAR
    documentation = (
        "Whether il_isbe_was_teen_parent_at_first_birth counts for this child. It "
        "doesn't if every teenage parent in the unit is shown not to be the "
        "child's parent: less than 12 years older, with a count of own children "
        "that linked children use up, or somebody else by the child's parent "
        "ids. A child who names the teenage parent always counts. An entered "
        "il_isbe_was_teen_parent_at_first_birth holds for everybody in the unit."
    )
    reference = (
        "https://www.isbe.net/Documents/Prevention-Initiative-Eligibility-Form.pdf#page=3",
        "https://www.isbe.net/Documents/pdg-eg-grant-enrollment-form.pdf#page=2",
    )
    defined_for = StateCode.IL

    def formula_2015(person, period, parameters):
        spm_unit = person.spm_unit.reference_entity
        unit_answer = "il_isbe_was_teen_parent_at_first_birth"
        teen = teens_at_first_birth(spm_unit, period, parameters)
        age = person("age", period)
        first, second = co_resident_parent_indices(person, period)
        parent_1 = person("parent_1_id", period)
        parent_2 = person("parent_2_id", period)
        names_two = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        # A count that linked children use up leaves no other own child.
        own_children = person("own_children_in_household", period)
        has_room = (own_children == 0) | (
            own_children > linked_child_count(person, period)
        )
        own_teen_parent = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.spm_unit):
            named = (first == member) | (second == member)
            # A parent of the child's named parent is a grandparent. Whoever
            # shares a named parent, at home or not, is a brother or sister.
            relative = np.zeros(person.count, dtype=bool)
            for parent, parent_id in ((first, parent_1), (second, parent_2)):
                relative |= (parent >= 0) & (
                    (first[parent] == member) | (second[parent] == member)
                )
                relative |= (parent_id != 0) & (
                    (parent_1[member] == parent_id) | (parent_2[member] == parent_id)
                )
            possible = (
                (age[member] - age >= PARENT_AGE_GAP)
                & has_room[member]
                & ~names_two
                & ~relative
            )
            own_teen_parent |= (member >= 0) & teen[member] & (named | possible)
        # An entered answer holds for the whole unit. Beside it, Core stores
        # false for a unit without one, which keeps the calculated answer.
        answer = spm_unit(unit_answer, period)
        whole_unit = ~spm_unit.any(teen)
        entries = entered_values(spm_unit, unit_answer, period)
        if entries is not None:
            entered = np.array([value is not None for value in entries])
            whole_unit |= entered
            if entered.any():
                answer = where(entered, answer, spm_unit.any(teen))
        # Nobody aged 12 or older takes a child's place. They keep the answer.
        return spm_unit.project(answer) & (
            spm_unit.project(whole_unit) | (age >= PARENT_AGE_GAP) | own_teen_parent
        )
