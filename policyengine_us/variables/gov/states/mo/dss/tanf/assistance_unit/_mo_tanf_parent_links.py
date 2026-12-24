import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def established_parent_indices(person, period):
    """Rows of each person's co-resident biological or adoptive parents.

    The shared parent ids also name stepparents, so each slot has a Missouri
    input that rules its parent out. A slot without such a parent is -1.
    """
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    return (
        np.where(person("mo_tanf_parent_1_is_biological_or_adoptive", year), first, -1),
        np.where(
            person("mo_tanf_parent_2_is_biological_or_adoptive", year), second, -1
        ),
    )


def parents_of(person, period, children, group=None):
    """Whether each person is an established parent of one of ``children``.

    ``group`` limits this to parents in the same group as the child, given
    as one group number per person.
    """
    parents = np.zeros(person.count, dtype=bool)
    for parent in established_parent_indices(person, period):
        relevant = children & (parent >= 0)
        if group is not None:
            relevant = relevant & (group[parent] == group)
        parents[parent[relevant]] = True
    return parents
