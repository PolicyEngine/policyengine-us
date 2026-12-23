from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)


class de_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Delaware TANF dependent child"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://delcode.delaware.gov/title31/c005/index.html#505",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=37",
        "https://archive.regulations.delaware.gov/register/march2025/final/28%20DE%20Reg%20673%2003-01-25.pdf#page=3",
    )
    documentation = (
        "Uses the SPM unit as the assistance unit. Supply monthly_age as of "
        "the first of the month to model an eighteenth birthday. Supply this "
        "variable directly when the person's assistance-unit role is known."
    )

    def formula(person, period, parameters):
        # Candidate: us-de:tanf-student-child-age
        under_age_limit = person("monthly_age", period) < 18
        year = period.this_year
        unit = person.spm_unit
        unit_ids = unit.reference_entity.members_entity_id
        parent_indices = co_resident_parent_indices(person, year)

        parent_in_unit = np.zeros(person.count, dtype=bool)
        for parent_index in parent_indices:
            same_unit = (parent_index >= 0) & (unit_ids[parent_index] == unit_ids)
            parent_in_unit[parent_index[same_unit & under_age_limit]] = True

        # Without a link, parent status and another potentially dependent
        # child in the unit identify the minor parent.
        unlinked_child = under_age_limit & ~has_parent_ids(person, year)
        other_child = unit.sum(unlinked_child) > unlinked_child
        parent_in_unit |= unlinked_parent(person, year) & other_child
        return under_age_limit & ~parent_in_unit
