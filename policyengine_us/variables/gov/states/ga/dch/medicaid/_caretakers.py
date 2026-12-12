from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
    # DFCS Chart 2610.1 excludes nonparent caretakers when a parent is home.
    # https://pamms.dhs.ga.gov/dfcs/medicaid/2610/
    first, second = co_resident_parent_indices(person, period)
    needs_caretaker = children & (first < 0) & (second < 0)
    for member in household_member_indices(person):
        caretaker = caretaker | (
            filer
            & (member >= 0)
            & (tax_unit[member] == tax_unit)
            & needs_caretaker[member]
        )
    spouse = medicaid_established_spouse_indices(person, period)
    return caretaker | ((spouse >= 0) & caretaker[spouse])
