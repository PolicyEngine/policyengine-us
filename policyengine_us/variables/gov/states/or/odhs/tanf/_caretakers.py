import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    linked_child_count,
    PARENT_AGE_GAP,
)

# Partners are rarely further apart in age; a grandparent nearly always is.
COUPLE_AGE_GAP = 16


def caretaker_flags(person, period):
    """Return parent, primary caretaker and co-resident spouse flags."""
    year = period.this_year
    marital_unit = person.marital_unit
    household_id = person.household.reference_entity.members_entity_id
    lives_with_spouse = (
        (marital_unit.nb_persons() == 2)
        & (marital_unit.min(household_id) == marital_unit.max(household_id))
        & ~marital_unit.any(person("is_separated", year))
    )
    # Another home's is_parent entry leaves this home's false. The child count
    # and the parent IDs still show who is a parent.
    is_parent = (
        person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
    )
    status = person("or_tanf_caretaker_relative_status", period)
    statuses = status.possible_values
    # Co-resident parenthood estimates primary responsibility when unknown.
    primary = (status == statuses.CARETAKER) | (
        (status == statuses.UNKNOWN) & is_parent
    )
    spouse = (
        lives_with_spouse
        & marital_unit.any(primary)
        & (status != statuses.NOT_CARETAKER)
    )
    return is_parent, primary, lives_with_spouse, primary | spouse


def possible_second_parent(person, period, caretakers):
    """People who may be the other parent although no entry says so.

    An unmarried father whom nobody names has the same entries as a friend of
    the family. A grandparent shows by age, and a sibling by a shared parent ID.
    """
    year = period.this_year
    age = person("age_in_month", period)
    own_id = person("person_id", year)
    first, second = person("parent_1_id", year), person("parent_2_id", year)
    status = person("or_tanf_caretaker_relative_status", period)
    open_slot = (first == 0) | (second == 0)
    index = np.arange(person.count)
    beside_parent = np.zeros(person.count, dtype=bool)
    has_child = np.zeros(person.count, dtype=bool)
    relative = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.spm_unit):
        other = (row >= 0) & (row != index)
        parent = other & caretakers[row]
        beside_parent |= parent & (np.abs(age - age[row]) < COUPLE_AGE_GAP)
        for mine in (first, second):
            relative |= parent & (mine != 0) & (mine == own_id[row])
            for theirs in (first[row], second[row]):
                relative |= parent & (theirs != 0) & (theirs == own_id)
                relative |= parent & (mine != 0) & (mine == theirs)
        has_child |= (
            other
            & ~caretakers[row]
            & open_slot[row]
            & (age - age[row] >= PARENT_AGE_GAP)
        )
    unknown = status == status.possible_values.UNKNOWN
    return unknown & ~caretakers & beside_parent & has_child & ~relative
