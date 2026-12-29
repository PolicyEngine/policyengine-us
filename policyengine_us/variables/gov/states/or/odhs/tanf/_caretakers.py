from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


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
