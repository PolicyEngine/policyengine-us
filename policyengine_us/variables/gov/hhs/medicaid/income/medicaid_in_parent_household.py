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


def household_spouse_rule(person, period, first, second):
    """Use the non-filer spouse test where the household identifies a pair."""
    is_spouse = _spouse_rule(person, period, first, second)
    # A pair in a larger home cannot be the default whole-household unit.
    use_spouse_rule = household_has_parent_ids(person, period) | (
        person.marital_unit.nb_persons() < person.household.nb_persons()
    )
    established = medicaid_established_spouse_indices(person, period)

    def spouse(member):
        return where(use_spouse_rule, is_spouse(member), member == established)

    return spouse


def household_spouse_indices(person, period):
    """Find the co-resident spouse even if the couple files separately."""
    is_spouse = household_spouse_rule(
        person, period, *medicaid_parent_indices(person, period)
    )
    spouse = np.full(person.count, -1, dtype=int)
    for member in household_member_indices(person):
        spouse = where((member >= 0) & is_spouse(member), member, spouse)
    return spouse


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
        family = person.family.reference_entity.members_entity_id
        is_spouse = household_spouse_rule(person, period, first, second)
        own = np.arange(person.count)
        parent = unlinked_parent(person, period)
        inferred = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            inferred = inferred | (
                (member >= 0)
                & (family[member] == family)
                & parent[member]
                & (member != own)
                & ~is_spouse(member)
            )
        return (
            (first >= 0)
            | (second >= 0)
            | (~has_parent_ids(person, period) & inferred)
            | person("medicaid_claimed_by_parent_in_tax_unit", period)
        )
