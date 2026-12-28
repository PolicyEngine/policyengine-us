from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    has_parent_ids,
)


class dc_ccsp_caregiver(Variable):
    value_type = bool
    entity = Person
    label = "Caregiver for DC Child Care Subsidy Program activity and job search"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Use co-resident parents in the SPM unit of eligible children attending "
        "care, or all eligible children if none has positive days. Include a "
        "linked tax head or spouse's partner on the return. When every such "
        "child has a linked parent, include their marital partner who heads "
        "a return or is a tax spouse, and parents reporting enough own children "
        "to account for everyone at least 15 years younger in the household. "
        "Enter the second parent's ID to distinguish them from a friend. "
        "If any child lacks a link, also use tax heads and spouses. Without "
        "parent IDs a grandparent heading the return is presumed to care for "
        "the child, so their DC unemployment benefits count. Supply "
        "caregiver status directly for other arrangements such as guardianship."
    )
    # PDF pages 8-10, 14, 28
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(person, period, parameters):
        proxy = person("is_tax_unit_head_or_spouse", period)
        if (
            period.start.year < FIRST_MODELED_YEAR
            or not has_parent_ids(person, period.this_year).any()
        ):
            return proxy

        child = person("dc_ccsp_eligible_child", period)
        attending = child & (
            person("childcare_attending_days_per_month", period.this_year) > 0
        )
        child = attending | (child & ~person.spm_unit.any(attending))
        unit = person.spm_unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        found = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            matches = child & (parent >= 0) & (unit[parent] == unit)
            found |= matches
            linked[parent[matches]] = True

        use_proxy = ~person.spm_unit.any(child) | person.spm_unit.any(child & ~found)
        linked_couple = proxy & person.tax_unit.any(linked & proxy)
        # Manual §§2.4 and 2.5.5 include co-resident parents and stepparents
        # even on separate returns. Count younger people across the whole home.
        marital = person.marital_unit.reference_entity.members_entity_id
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        age = person("age", period.this_year)
        younger = np.zeros(person.count, dtype=int)
        partner = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            here = member >= 0
            younger += here & (age - age[member] >= PARENT_AGE_GAP)
            partner |= (
                here
                & linked[member]
                & (unit == unit[member])
                & (tax_unit != tax_unit[member])
                & (marital == marital[member])
            )
        own = person("own_children_in_household", period.this_year)
        other_parent = own >= max_(younger, 1)
        additional = ~use_proxy & ((proxy & partner) | other_parent)
        return linked | linked_couple | (use_proxy & proxy) | additional
