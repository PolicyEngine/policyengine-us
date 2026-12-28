from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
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
        "Include a linked tax head's spouse or a linked spouse's tax head. "
        "Use tax heads and spouses when no parent is found in the child's "
        "household and SPM unit, even if a parent ID was entered. Supply "
        "caregiver status directly for other arrangements such as guardianship."
    )
    # PDF pages 8-10, 14, 28
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(person, period, parameters):
        proxy = person("is_tax_unit_head_or_spouse", period)
        if not has_parent_ids(person, period.this_year).any():
            return proxy
        # The child age limits have no value before the first modeled year, so
        # the eligible children, and with them their parents, can't be told.
        if period.start.year < FIRST_MODELED_YEAR:
            return proxy

        child = person("dc_ccsp_eligible_child", period)
        unit = person.spm_unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        found = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            matches = child & (parent >= 0) & (unit[parent] == unit)
            found |= matches
            linked[parent[matches]] = True

        use_proxy = ~person.spm_unit.any(child) | person.spm_unit.any(child & ~found)
        linked_couple = proxy & person.tax_unit.any(linked & proxy)
        return linked | linked_couple | (use_proxy & proxy)
