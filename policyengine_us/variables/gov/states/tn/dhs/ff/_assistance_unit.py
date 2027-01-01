from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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


def every_child_names_two_parents(person, period, child, parent):
    """Whether no parent can be missing among the adults of each unit.

    Each dependent child in the unit must name two different parents, and
    one of them must be an adult parent in the unit.
    """
    year = period.this_year
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    unit = person.spm_unit
    units = unit.reference_entity.members_entity_id
    at_home = np.zeros(person.count, dtype=bool)
    for index in co_resident_parent_indices(person, year):
        at_home |= (index >= 0) & (units[index] == units) & parent[index]
    named = (first != 0) & (second != 0) & (first != second) & at_home
    return unit.any(child) & ~unit.any(child & ~named)


def outside_relative(person, period, child, parent, parameters):
    year = period.this_year
    unit = person.spm_unit
    units = unit.reference_entity.members_entity_id
    count = person("own_children_in_household", year)
    accounted_for = unit.any(parent & (count >= unit.sum(~parent)))
    related = accounted_for & ~unnamed_parent(person, period, child, parent)
    # A stepparent can be in the group, so the parent's spouse stays.
    filer = person("is_tax_unit_head_or_spouse", year)
    married = person.marital_unit.any(parent) | (
        filer & person.tax_unit.any(filer & parent)
    )
    # A marriage entered only as yes or no can be the parent's, so everybody
    # stays unless a marital unit or a joint return shows whose it is.
    couple = person.marital_unit.nb_persons() > 1
    couple |= person("is_tax_unit_spouse", year)
    # Another household's tax roles can hide a couple on a joint return.
    couples = couples_by_household(person.simulation)
    if couples is not None:
        partner, _ = couples
        paired = partner >= 0
        # Each point on a chart repeats the same people in the same order.
        parents = parent.reshape(-1, len(partner))
        married |= (paired & parents[:, partner]).ravel()
        couple |= np.tile(paired, len(parents))
    reported = unit("spm_unit_is_married", year)
    reported = reported | person.tax_unit("cohabitating_spouses", year)
    # Without entered families, a calculated is_married spans every home.
    if has_input_for_period(person.simulation, "is_married", year):
        reported = reported | person.family("is_married", year)
    married |= unit.any(reported) & ~unit.any(couple)
    related |= (
        every_child_names_two_parents(person, period, child, parent)
        & ~married
        & ~possible_parent(person, year)
    )
    for index in co_resident_parent_indices(person, year):
        local = (index >= 0) & (units[index] == units)
        related |= local & parent[index]
        related[index[local & parent]] = True
    # Missing school information cannot rule out graduation before 19.
    age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    grown = person("age", year) >= age_limit.student
    return related & grown & ~child & ~parent & ~person("is_pregnant", period)


def is_caretaker(person, period, parameters):
    child = is_dependent_child(person, period, parameters)
    adult = ~child
    parent = person("is_parent", period.this_year) & adult
    # Identify parents before exclusions so an excluded parent does not
    # transfer caretaker status to a different adult in the same unit.
    return parent | (adult & ~person.spm_unit.any(parent))
