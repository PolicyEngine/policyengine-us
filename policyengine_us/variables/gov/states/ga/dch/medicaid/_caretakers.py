from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
    linked_child_count,
)


def ga_medicaid_caretakers_of(person, period, children):
    """Co-resident parents, tax-filer caretakers and their co-resident spouses."""
    filer = person("is_tax_unit_head_or_spouse", period) & ~person(
        "is_tax_unit_dependent", period
    )
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    caretaker = linked_child_count(person, period, children) > 0
    for member in household_member_indices(person):
        caretaker = caretaker | (
            filer & (member >= 0) & (tax_unit[member] == tax_unit) & children[member]
        )
    spouse = medicaid_established_spouse_indices(person, period)
    return caretaker | ((spouse >= 0) & caretaker[spouse])
