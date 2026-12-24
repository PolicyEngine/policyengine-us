from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.eligibility.ia_fip_caretaker_role import (
    lives_with_another,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class ia_fip_child_has_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Child lives with their own Iowa FIP parent or specified relative"
    definition_period = MONTH
    defined_for = "ia_fip_is_child"
    reference = "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1"

    def formula(person, period, parameters):
        year = period.this_year
        role = person("ia_fip_caretaker_role", period)
        r = role.possible_values
        parent = role == r.PARENT
        unit_id = person.spm_unit.reference_entity.members_entity_id
        named_parent = np.zeros(person.count, dtype=bool)
        for index in co_resident_parent_indices(person, year):
            named_parent |= (index >= 0) & (unit_id[index] == unit_id) & parent[index]
        reported = person("ia_fip_reported_caretaker_role", period)
        # Minors who are parents or relatives don't count as their own caretaker.
        reported_parent = reported == r.PARENT
        presumed_parent = ~has_parent_ids(person, year) & (
            lives_with_another(person, parent)
            | (person.spm_unit.sum(reported_parent) > reported_parent)
        )
        # The inputs don't say which child a specified relative cares for.
        relative = (
            (reported == r.STEPPARENT)
            | (role == r.INCLUDED_RELATIVE)
            | (role == r.EXCLUDED_RELATIVE)
        )
        return (
            named_parent | presumed_parent | (person.spm_unit.sum(relative) > relative)
        )
