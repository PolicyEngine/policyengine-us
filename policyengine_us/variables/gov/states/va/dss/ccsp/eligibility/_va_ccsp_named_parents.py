import numpy as np

from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def named_parents(spm_unit, period, adult, role):
    """Return named adults and units with a named parent for every child in care."""
    person = spm_unit.members
    year = period.this_year
    in_care = person("va_ccsp_child_eligible", period) & (
        person("childcare_attending_days_per_month", year) > 0
    )
    candidate = adult & (role == role.possible_values.NOT_STATED)
    units = spm_unit.members_entity_id
    named = np.zeros(person.count, dtype=bool)
    has_parent = np.zeros(person.count, dtype=bool)
    for index in co_resident_parent_indices(person, year):
        local = in_care & (index >= 0) & (units[index] == units) & candidate[index]
        named[index[local]] = True
        has_parent |= local
    return named, spm_unit.any(in_care) & ~spm_unit.any(in_care & ~has_parent)
