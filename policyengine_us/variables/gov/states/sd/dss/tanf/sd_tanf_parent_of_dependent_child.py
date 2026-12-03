from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_dependent_child import (
    FULL_TIME_SECONDARY_AGE_LIMIT,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)


class sd_tanf_parent_of_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Parent of a South Dakota TANF dependent child in the SPM unit"
    documentation = (
        "Uses parent IDs and reported parenthood when available. "
        "For children with unknown parent IDs in units with no identified parent, "
        "approximates parenthood for adults 19 or older with a 12-to-50-year age gap. "
        "Supply this flag for each parent when the fallback cannot distinguish "
        "parents from other relatives or household members."
    )
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A04.html",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        year = period.this_year
        child = person("sd_tanf_dependent_child", period)
        unit_id = person.spm_unit.reference_entity.members_entity_id
        linked_parent = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, year):
            matching = child & (parent >= 0) & (unit_id[parent] == unit_id)
            linked_parent |= np.bincount(parent[matching], minlength=person.count) > 0

        unknown_child = child & ~has_parent_ids(person, year)
        reported_parent = unlinked_parent(person, year) & person.spm_unit.any(
            unknown_child
        )
        identified_parent = linked_parent | reported_parent

        # The age gap imputes a relationship when relationship inputs are missing.
        age = person("monthly_age", period)
        youngest = person.spm_unit.min(where(unknown_child, age, np.inf))
        oldest = person.spm_unit.max(where(unknown_child, age, -np.inf))
        plausible_parent = (
            (age >= FULL_TIME_SECONDARY_AGE_LIMIT)
            & (age - youngest >= 12)
            & (age - oldest <= 50)
        )
        return identified_parent | (
            ~person.spm_unit.any(identified_parent) & plausible_parent
        )
