from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
    medicaid_parent_indices,
)
from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    _spouse_rule,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
    household_member_indices,
    has_parent_ids,
    unlinked_parent,
)


class medicaid_in_parent_household(Variable):
    value_type = bool
    entity = Person
    label = "In a parent’s household for Medicaid income counting"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2_i",
        # PDF pages 34-35
        "https://ffic.myflfamilies.com/manual/2200.pdf#page=34",
    )

    def formula(person, period, parameters):
        first, second = medicaid_parent_indices(person, period)
        is_spouse = _spouse_rule(person, period, first, second)
        family = person.family.reference_entity.members_entity_id
        linked = household_has_parent_ids(person, period)
        established = medicaid_established_spouse_indices(person, period)
        own = np.arange(person.count)
        parent = unlinked_parent(person, period)
        inferred = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            inferred = inferred | (
                (member >= 0)
                & (family[member] == family)
                & parent[member]
                & (member != own)
                & ~where(linked, is_spouse(member), member == established)
            )
        return (
            (first >= 0)
            | (second >= 0)
            | (~has_parent_ids(person, period) & inferred)
            | person("medicaid_claimed_by_parent_in_tax_unit", period)
        )
