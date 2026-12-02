import numpy as np
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    unlinked_parent,
)


def child_age_eligible(person, year, parameters):
    p = parameters(year).gov.states.wi.dcf.works.dependent_child
    age = person("age", year)
    older_student = (
        person("is_in_secondary_school", year)
        & person("is_full_time_student", year)
        & person("wi_works_completes_secondary_school_before_19", year)
    )
    return (age < p.age_limit) | ((age < p.student_age_limit) & older_student)


def resident_parents(person, year, can_be_dependent):
    """Parent rows for the W-2 group modeled within each SPM unit."""
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    first = np.where((first >= 0) & (unit[first] == unit), first, -1)
    second = np.where((second >= 0) & (unit[second] == unit), second, -1)

    # A person with a reported parent can only be assigned to that parent.
    # Without links, prefer a reported parent in the family, then an adult
    # in the same family and tax unit. The closest candidate by rank is
    # the oldest adult within each of those two categories.
    infer = can_be_dependent & ~has_parent_ids(person, year)
    age = person("age", year)
    unlinked = unlinked_parent(person, year)
    family = person.family.reference_entity.members_entity_id
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    row = np.arange(person.count)
    rank = np.full(person.count, -np.inf)
    for other in group_member_indices(person.spm_unit):
        candidate = (
            infer
            & (other >= 0)
            & (other != row)
            & (family[other] == family)
            & (age[other] >= 18)
        )
        candidate_rank = np.where(
            unlinked[other], 2, np.where(tax_unit[other] == tax_unit, 1, 0)
        )
        better = (
            candidate
            & (candidate_rank > 0)
            & (
                (candidate_rank > rank)
                | ((candidate_rank == rank) & (age[other] > age[first]))
            )
        )
        first = np.where(better, other, first)
        rank = np.where(better, candidate_rank, rank)
    return first, second


def parents_of(children, parents):
    rows = np.concatenate([parent[children] for parent in parents])
    return np.bincount(rows[rows >= 0], minlength=children.size) > 0


def children_of(adults, parents):
    first, second = parents
    return ((first >= 0) & adults[first]) | ((second >= 0) & adults[second])
