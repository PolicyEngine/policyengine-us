from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class dc_ccsp_caregiver(Variable):
    value_type = bool
    entity = Person
    label = "Caregiver for DC Child Care Subsidy Program activity and job search"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Use eligible children's co-resident parents in the same SPM unit. "
        "Use tax heads and spouses for children without parent IDs. Supply "
        "caregiver status directly for other arrangements such as guardianship."
    )
    # PDF pages 9-10, 14, 28
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=9"

    def formula(person, period, parameters):
        proxy = person("is_tax_unit_head_or_spouse", period)
        known = has_parent_ids(person, period.this_year)
        if not known.any():
            return proxy

        child = person("dc_ccsp_eligible_child", period)
        unit = person.spm_unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            matches = child & (parent >= 0) & (unit[parent] == unit)
            linked[parent[matches]] = True

        use_proxy = ~person.spm_unit.any(child) | person.spm_unit.any(child & ~known)
        return linked | (use_proxy & proxy)
