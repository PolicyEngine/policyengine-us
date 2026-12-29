from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


def receives_ssi(person, period):
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def assistance_unit_size(spm_unit, period):
    size = spm_unit("spm_unit_size", period.this_year)
    size = where(size == 0, spm_unit.nb_persons(), size)
    excluded = ~spm_unit.members("tn_ff_is_assistance_unit_member", period)
    # Empty groups fail eligibility, but vectorized lookups still need a valid key.
    return max_(1, size - spm_unit.sum(excluded).astype(int))


def is_dependent_child(person, period, parameters):
    year = period.this_year
    student = person("is_in_secondary_school", year)
    if parameters.gov.hhs.tanf.cash.eligibility.age_limit.non_student(period) is None:
        # Tennessee payment standards predate the July 2010 federal age limits.
        limit = parameters.gov.states.tn.dhs.ff.secondary_student_age_limit(period)
        if limit is not None:
            # A pupil of 18 and a half is still 18.
            student = student & (np.floor(person("age", year)) <= limit)
        return ~person("is_adult", year) | student
    age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    return person("age", year) < where(
        student, age_limit.student, age_limit.non_student
    )


def adult_parent(person, period, child):
    return ~child & is_parent_of_child_in_spm_unit(person, period.this_year, child)


def unnamed_parent(person, period, child, parent):
    # A single ID can leave the other parent unidentified, even when
    # the named parent lives elsewhere.
    year = period.this_year
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    one_parent = (first != 0) ^ (second != 0)
    candidate = ~child & ~parent & possible_parent(person, year)
    candidate &= person.spm_unit.any(child & one_parent)

    # A parent’s own parent or grown child remains a relative.
    units = person.spm_unit.reference_entity.members_entity_id
    for index in co_resident_parent_indices(person, year):
        local = (index >= 0) & (units[index] == units)
        candidate &= ~(local & parent[index])
        candidate[index[local & parent]] = False
    return candidate


def outside_relative(person, period, child, parent, parameters):
    # Only explicit links within the unit or a count covering every
    # nonparent can distinguish these relatives from a second parent.
    unit = person.spm_unit
    units = unit.reference_entity.members_entity_id
    count = person("own_children_in_household", period.this_year)
    accounted_for = unit.any(parent & (count >= unit.sum(~parent)))
    related = accounted_for & ~unnamed_parent(person, period, child, parent)
    for index in co_resident_parent_indices(person, period.this_year):
        local = (index >= 0) & (units[index] == units)
        related |= local & parent[index]
        related[index[local & parent]] = True
    # Missing school information cannot rule out graduation before 19.
    age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    grown = person("age", period.this_year) >= age_limit.student
    return related & grown & ~child & ~parent & ~person("is_pregnant", period)


def parents_absent(person, period, child):
    """Every dependent child names two different parents outside the home."""
    year = period.this_year
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    absent = (first != 0) & (second != 0) & (first != second)
    for index in co_resident_parent_indices(person, year):
        absent &= index < 0
    # An ambiguous or self link can also resolve to -1.
    ids = person("person_id", year)
    for row in household_member_indices(person):
        absent &= (row < 0) | ((first != ids[row]) & (second != ids[row]))
    unit = person.spm_unit
    return unit.any(child) & ~unit.any(child & ~absent)


def grown_pupil(person, period, parameters, child):
    year = period.this_year
    adult = ~child
    pupil = person("is_in_secondary_school", year)
    limit = parameters(period).gov.states.tn.dhs.ff.secondary_student_age_limit
    # Only narrow the adult fallback. Enrollment alone says nothing about
    # whether the pupil is raising the child.
    return (
        adult
        & pupil
        & (np.floor(person("age", year)) > limit)
        & ~person("is_pregnant", year)
        & ~person.spm_unit.any(adult & person("is_parent", year))
        & person.spm_unit.any(adult & ~pupil)
        & parents_absent(person, period, child)
    )


def is_caretaker(person, period, parameters):
    child = is_dependent_child(person, period, parameters)
    adult = ~child
    parent = person("is_parent", period.this_year) & adult
    # Identify parents before exclusions so an excluded parent does not
    # transfer caretaker status to a different adult in the same unit.
    if "2008-11" <= str(period) < "2010-07":
        adult &= ~grown_pupil(person, period, parameters, child)
    return parent | (adult & ~person.spm_unit.any(parent))
