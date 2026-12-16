from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
        first, second = co_resident_parent_indices(person, period)
        # Without links, use the same family proxy as the non-filer budget.
        # A young parent cannot count as their own parent.
        parent = unlinked_parent(person, period)
        spouse = medicaid_established_spouse_indices(person, period)
        partner_parent = (spouse >= 0) & parent[spouse]
        others = person.family.sum(parent) - parent - partner_parent
        inferred = ~has_parent_ids(person, period) & (others > 0)
        return (
            (first >= 0)
            | (second >= 0)
            | inferred
            | person("medicaid_claimed_by_parent_in_tax_unit", period)
        )
