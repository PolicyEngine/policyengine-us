from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    likely_different_generations,
    listed_parent_child,
    no_parent_entries,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


class medicaid_claimed_by_listed_parent(Variable):
    value_type = bool
    entity = Person
    label = "Child claimed for Medicaid by a parent listed as a dependent"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(1)",
        "https://uscode.house.gov/us/usc/t26/s152/#c-4-C",
    )

    def formula(person, period, parameters):
        parent = person("medicaid_listed_adult_must_file", period) & ~person(
            "medicaid_listed_adult_files_alone", period
        )
        if not np.any(parent):
            return parent
        child = listed_parent_child(person, period)
        unit = person.tax_unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        for index in co_resident_parent_indices(person, period):
            linked |= (index >= 0) & parent[index] & (unit[index] == unit)
        linked &= ~person("medicaid_claimed_by_parent_in_tax_unit", period)

        # With partial links, assign the remaining children only if one
        # parent's remaining count covers all of them.
        unlinked = child & ~has_parent_ids(person, period)
        remaining = person("own_children_in_household", period) - linked_child_count(
            person, period
        )
        age = person("age", period)
        head_age = person.tax_unit.max(person("is_tax_unit_head", period) * age)
        candidate = parent & (np.abs(head_age - age) >= PARENT_AGE_GAP)
        counted = person.tax_unit.any(
            candidate & (remaining >= person.tax_unit.sum(unlinked))
        )
        generations = candidate & likely_different_generations(person, period)
        oldest = person.tax_unit.max(where(generations, age, 0))
        inferred = no_parent_entries(person, period) & (oldest - age >= PARENT_AGE_GAP)
        return (child & linked) | (unlinked & (counted | inferred))
