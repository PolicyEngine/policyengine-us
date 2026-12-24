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


def lives_with_spouse(person, period):
    # When marital units are left out, the model infers couples and can pair a
    # parent with their grown child. A linked parent is never the spouse.
    in_couple = person.marital_unit.nb_persons() == 2
    return in_couple & ~lives_with_parent(person, period, person.marital_unit)
