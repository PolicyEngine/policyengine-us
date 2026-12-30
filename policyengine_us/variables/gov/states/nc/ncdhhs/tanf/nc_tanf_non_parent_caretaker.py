from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_excluded_non_parent_adult import (
    may_be_unnamed_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class nc_tanf_non_parent_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Identified North Carolina Work First non-parent caretaker or spouse"
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2"
    )

    # The age limit for children starts in 1997, as the program does.
    def formula_1997(person, period, parameters):
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        age = person("age", period)
        child = (age < age_limit) | person("nc_tanf_pupil_of_18", period)
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        # An open parent ID can account for an own child even when the
        # adult also reports raising a grandchild.
        possible = may_be_unnamed_parent(person, period, child)
        grandparent = person("is_grandparent_raising_grandchild", period)
        count = person("own_children_in_household", period)
        linked = linked_child_count(person, period)
        # A marked grandparent's only child in the unit is the grandchild.
        # With another child, a parent flag alone can explain an open ID.
        own_child = (count > 0) | (
            grandparent
            & person("is_parent", period)
            & (count == 0)
            & (linked == 0)
            & (person.spm_unit.sum(child) >= 2)
        )
        # Two absent parents can leave no ID for a resident stepparent.
        # The excess count could instead refer to another co-resident.
        first = person("parent_1_id", period)
        second = person("parent_2_id", period)
        blank = (first == 0) | (second == 0) | (first == second)
        unit = person.spm_unit.reference_entity.members_entity_id
        other_child = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            other_child |= (
                (member >= 0)
                & (~child[member] | (unit[member] != unit))
                & blank[member]
                & (age - age[member] >= PARENT_AGE_GAP)
            )
        stepparent = ~grandparent & (count > linked) & ~other_child
        parent_or_spouse = person.marital_unit.any(
            parent | (own_child & possible) | stepparent
        )
        # A relative and their spouse leave together unless either is a parent.
        marked = person.marital_unit.any(grandparent)
        identified = marked | person.marital_unit.any(~child & ~possible)
        return ~child & person.spm_unit.any(child) & ~parent_or_spouse & identified
