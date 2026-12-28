from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def lives_with_parent(person, period, group):
    """Whether a linked parent is in the same group, such as the SPM unit."""
    ids = group.members_entity_id
    found = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        found |= (parent >= 0) & (ids[parent] == ids)
    return found


def spouse_index(person, period):
    """Row of each person's spouse, or -1."""
    own = np.arange(person.count)
    in_couple = person.marital_unit.nb_persons() == 2
    other = np.where(in_couple, person.marital_unit.sum(own) - own, own).astype(int)
    # When marital units are left out, the model infers couples and can pair a
    # parent with their grown child, or two siblings. Neither is a couple.
    related = np.zeros(person.count, dtype=bool)
    parents = co_resident_parent_indices(person, period)
    for parent in parents:
        related |= (parent == other) | (parent[other] == own)
        for other_parent in parents:
            related |= (parent >= 0) & (parent == other_parent[other])
    return np.where(in_couple & ~related, other, -1)


def partner_index(person, period):
    """Row of each person's spouse, or else of their child's other linked parent."""
    first, second = co_resident_parent_indices(person, period)
    both = (first >= 0) & (second >= 0)
    partner = np.full(person.count, -1)
    partner[first[both]] = second[both]
    partner[second[both]] = first[both]
    spouse = spouse_index(person, period)
    return np.where(spouse >= 0, spouse, partner)
