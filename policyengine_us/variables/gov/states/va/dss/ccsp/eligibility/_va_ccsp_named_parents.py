import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def children_in_care(spm_unit, period):
    person = spm_unit.members
    year = period.this_year
    return person("va_ccsp_child_eligible", period) & (
        person("childcare_attending_days_per_month", year) > 0
    )


def named_parents(spm_unit, period, adult, role):
    """Return named adults and units with a named parent for every child in care."""
    person = spm_unit.members
    year = period.this_year
    in_care = children_in_care(spm_unit, period)
    candidate = adult & (role == role.possible_values.NOT_STATED)
    units = spm_unit.members_entity_id
    named = np.zeros(person.count, dtype=bool)
    has_parent = np.zeros(person.count, dtype=bool)
    for index in co_resident_parent_indices(person, year):
        local = in_care & (index >= 0) & (units[index] == units) & candidate[index]
        named[index[local]] = True
        has_parent |= local
    return named, spm_unit.any(in_care) & ~spm_unit.any(in_care & ~has_parent)


def additional_activity_parents(spm_unit, period, member):
    """Include minor parents and counts that require a child in local care."""
    person = spm_unit.members
    year = period.this_year
    age = person("age", year)
    units = spm_unit.members_entity_id
    in_care = children_in_care(spm_unit, period)
    first, second = co_resident_parent_indices(person, year)
    minor = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        local = in_care & (index >= 0) & (units[index] == units)
        minor[index[local]] = age[index[local]] < 18

    # A link consumes one child from the household count, even outside
    # this SPM unit or when the child has no attendance.
    remaining = person("own_children_in_household", year) - linked_child_count(
        person, year
    )
    if not np.any(remaining > 0):
        return minor

    first_id = person("parent_1_id", year)
    second_id = person("parent_2_id", year)
    open_slot = (first_id == 0) | (second_id == 0)
    person_id = person("person_id", year)
    rows = np.arange(person.count)
    unresolved = np.zeros(person.count, dtype=bool)
    possible = np.zeros(person.count, dtype=int)
    alternatives = np.zeros(person.count, dtype=int)
    for child in household_member_indices(person):
        # A grown child or a child in another unit can explain the count.
        # A nonresident parent's ID still occupies a slot.
        # A duplicate ID may refer to this reporter without resolving to
        # them. Their count cannot reliably be allocated in that case.
        mentions = (first_id[child] == person_id) | (second_id[child] == person_id)
        unlinked = (first[child] != rows) & (second[child] != rows)
        unresolved |= (child >= 0) & (person_id != 0) & mentions & unlinked
        available = (child >= 0) & (age[child] < age) & open_slot[child] & unlinked
        possible += available
        alternatives += available & (~in_care[child] | (units[child] != units))
    required = (remaining > alternatives) & (remaining <= possible)
    return minor | (member & required & ~unresolved)
