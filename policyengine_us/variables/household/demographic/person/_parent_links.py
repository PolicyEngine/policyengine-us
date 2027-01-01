"""Parent links from the optional parent_1_id and parent_2_id person inputs.

Rules shared by every formula that reads the links:

- Each id names the person_id of one of the person's parents (natural,
  adoptive or step); 0 means unknown, so real person ids must be nonzero.
- Id contract. Person ids must be nonzero int32 values, distinct within
  every household and every tax unit. When a tax unit spans households or a
  medicaid_claiming_tax_unit_id is set, an id can resolve outside the
  household, so person ids must then be distinct across the whole
  simulation. Reusing ids across households is safe only when every tax unit
  lies inside one household and no known claiming tax unit is set.
- Parenthood is identity and residence is a separate condition. Ids resolve
  against the members of one group: the household when a rule requires
  living together, the claiming tax unit when a rule asks who claims the
  person. An id that names a co-resident resolves to that co-resident: it
  can then match a tax unit member elsewhere only if that member is the
  co-resident. Under the contract this changes nothing; when ids collide
  across households it is a tie-break, not a recovered identity.
- Input that breaks the contract gets a defined, member-order-free fallback,
  not a legal identity: an id that matches two members of one group
  resolves to neither, so it acts as an absent parent.
- An id that names a parent outside the simulation must be unique to that
  parent and the same for each of their children, because the SSI spousal
  allocation compares ids to find siblings.
- A person is a parent when own_children_in_household is positive or when a
  co-resident person's id names them. Neither source erases the other.
- A household has links when any member has a nonzero id. Formulas keep
  their original expressions in households without links.
- An unlinked parent is a parent (is_parent, formula or input) some of whose
  children no id names: nobody's id names them, or own_children_in_household
  exceeds the co-resident ids that do. Without links this is is_parent
  itself. Unlinked parents are the only parents the family-level and
  tax-unit-level proxies may still assign to a person without ids, so a link
  in one household never makes its parent the presumed parent of someone
  else's child in another.

Temporary memory is linear in the number of people, and work is linear in
people times the largest household or tax unit size.
"""

import numpy as np

# Someone less than this many years younger is not taken for a person's child.
# Not parameterized because this is an imputation rather than a policy rule.
PARENT_AGE_GAP = 12


def group_member_indices(group):
    """Yield each co-member's row index, projected to every member of a group.

    ``group`` is a person-level projector such as ``person.household``.
    Iterate over positions within the group, not over pairs of people.
    Membership comes from the entity structure, not optional group ID inputs.
    A missing position is -1 and must be masked before using its values.
    """
    indices = np.arange(group.reference_entity.members.count)
    positions = group.reference_entity.members_position
    for position in range(int(np.max(positions, initial=-1)) + 1):
        yield group.value_nth_person(position, indices, default=-1)


def household_member_indices(person):
    """Yield each co-resident's row index, projected to every household member."""
    return group_member_indices(person.household)


def has_parent_ids(person, period):
    return (person("parent_1_id", period) != 0) | (person("parent_2_id", period) != 0)


def household_has_parent_ids(person, period):
    """Whether any member of each person's household has a nonzero parent id."""
    return person.household.any(has_parent_ids(person, period))


def _parent_indices(person, period, group):
    """Resolve both parent slots among the members of ``group``.

    Unresolved slots are -1. A second slot that repeats the first names no
    second parent, so each resolved parent appears once per person. A slot
    whose id matches more than one other member breaks the id contract and
    resolves to no one, whatever the member order.
    """
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    first = np.full(person.count, -1, dtype=int)
    second = np.full(person.count, -1, dtype=int)
    if not np.any((parent_1 != 0) | (parent_2 != 0)):
        return first, second

    person_id = person("person_id", period)
    own_index = np.arange(person.count)
    first_matches = np.zeros(person.count, dtype=int)
    second_matches = np.zeros(person.count, dtype=int)
    for member in group_member_indices(group):
        valid = (member >= 0) & (member != own_index)
        member_id = person_id[member]
        names_first = valid & (parent_1 != 0) & (parent_1 == member_id)
        names_second = valid & (parent_2 != 0) & (parent_2 == member_id)
        first = np.where(names_first, member, first)
        second = np.where(names_second, member, second)
        first_matches += names_first
        second_matches += names_second
    first = np.where(first_matches == 1, first, -1)
    second = np.where(second_matches == 1, second, -1)
    second = np.where(second == first, -1, second)
    return first, second


def co_resident_parent_indices(person, period):
    """Rows of the parents each person's ids name within their household.

    The rows are person-level variables, so a simulation works each one out
    once a year however many formulas ask.
    """
    year = period.this_year
    return (
        person("co_resident_parent_1_index", year),
        person("co_resident_parent_2_index", year),
    )


def tax_unit_parent_indices(person, period):
    """Rows of the parents each person's ids name within their tax unit.

    A parent who claims the person is recognized wherever either one lives.
    An id that names a co-resident names that person, so a tax unit member
    elsewhere who shares the person_id is not the parent: the slot is the
    co-resident when they belong to the tax unit and unresolved otherwise.
    """
    first, second = _parent_indices(person, period, person.tax_unit)
    home_first, home_second = co_resident_parent_indices(person, period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id

    def prefer_co_resident(slot, home):
        in_unit = np.where(tax_unit[home] == tax_unit, home, -1)
        return np.where(home >= 0, in_unit, slot)

    return prefer_co_resident(first, home_first), prefer_co_resident(
        second, home_second
    )


def linked_child_count(person, period, children=None):
    """Count the co-resident people whose parent ids name each person.

    ``children`` limits the count to a boolean selection of people.
    """
    first, second = co_resident_parent_indices(person, period)
    if children is not None:
        first, second = first[children], second[children]
    parents = np.concatenate((first, second))
    return np.bincount(parents[parents >= 0], minlength=person.count)


def unlinked_parent(person, period):
    """Whether a person is a parent some of whose children no id names.

    Without links this is is_parent, including an is_parent input.
    """
    is_parent = person("is_parent", period)
    linked = linked_child_count(person, period)
    return is_parent & (
        (linked == 0) | (person("own_children_in_household", period) > linked)
    )


def identified_parent(person, period):
    """Include child counts and links even when another home supplies is_parent.

    An explicit is_parent input defaults everyone else's value to False,
    bypassing the formula that normally combines these two sources.
    """
    return (
        person("is_parent", period)
        | (person("own_children_in_household", period) > 0)
        | (linked_child_count(person, period) > 0)
    )


def possible_parent(person, period):
    """Whether a person may be the parent of a child whose ids name no one.

    This is unlinked_parent, without its dependence on other households: one
    is_parent input anywhere gives everyone without one False, so a person's
    own child count identifies them too.
    """
    return unlinked_parent(person, period) | (
        person("own_children_in_household", period) > linked_child_count(person, period)
    )


def is_parent_of_any(person, period, children):
    """Whether any of a boolean selection of people is each person's child.

    A child with ids belongs to the co-resident parents they name. A child
    without ids may belong to any unlinked parent in their tax unit, which
    cannot tell a grandparent or an unrelated parent from the child's parent.
    """
    children_without_ids = children & ~has_parent_ids(person, period)
    return (linked_child_count(person, period, children) > 0) | (
        unlinked_parent(person, period)
        & (person.tax_unit.sum(children_without_ids) > 0)
    )


def is_parent_of_child_in_spm_unit(person, period, children):
    """Whether each person is a parent of one of ``children`` in their SPM unit.

    A child with ids belongs only to the parents they name. A child without
    ids may belong to any other possible parent in the unit.
    """
    first, second = co_resident_parent_indices(person, period)
    units = person.spm_unit.reference_entity.members_entity_id
    first = first[children & (first >= 0) & (units[first] == units)]
    second = second[children & (second >= 0) & (units[second] == units)]
    parents = np.concatenate((first, second))
    linked = np.bincount(parents, minlength=person.count) > 0
    children_without_ids = children & ~has_parent_ids(person, period)
    others_without_ids = person.spm_unit.sum(children_without_ids) - (
        children_without_ids
    )
    return linked | (possible_parent(person, period) & (others_without_ids > 0))
