from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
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
    age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", year)
    return person("age", year) < where(
        student, age_limit.student, age_limit.non_student
    )


def adult_parent(person, period, child):
    return ~child & is_parent_of_child_in_spm_unit(person, period.this_year, child)


def outside_relative(person, period, child, parent):
    # Only explicit links within the unit or a count covering every
    # nonparent can distinguish these relatives from a second parent.
    unit = person.spm_unit
    units = unit.reference_entity.members_entity_id
    count = person("own_children_in_household", period.this_year)
    accounted_for = unit.any(parent & (count >= unit.sum(~parent)))
    related = accounted_for.copy()
    for index in co_resident_parent_indices(person, period.this_year):
        local = (index >= 0) & (units[index] == units)
        related |= local & parent[index]
        related[index[local & parent]] = True
    return related & ~child & ~parent & ~person("is_pregnant", period)


def is_caretaker(person, period, parameters):
    child = is_dependent_child(person, period, parameters)
    adult = ~child
    parent = person("is_parent", period.this_year) & adult
    # Identify parents before exclusions so an excluded parent does not
    # transfer caretaker status to a different adult in the same unit.
    return parent | (adult & ~person.spm_unit.any(parent))
