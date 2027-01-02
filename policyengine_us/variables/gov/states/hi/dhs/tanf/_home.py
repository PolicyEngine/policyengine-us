from policyengine_us.model_api import np


def count_at_home(person, condition, *groups):
    """Count matching people who share a household and all given groups."""
    ids = [
        group.reference_entity.members_entity_id
        for group in (person.household, *groups)
    ]
    _, index = np.unique(np.column_stack(ids), axis=0, return_inverse=True)
    index = index.ravel()
    return np.bincount(index, weights=condition)[index]


def has_relative_at_home(person, condition):
    """Look in either the SPM unit or the family, excluding self and spouse."""

    def has_other(group):
        return count_at_home(person, condition, group) > count_at_home(
            person, condition, group, person.marital_unit
        )

    return has_other(person.spm_unit) | has_other(person.family)
