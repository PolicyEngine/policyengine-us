from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


class lives_with_own_child_for_medicaid_ce(Variable):
    value_type = bool
    entity = Person
    label = (
        "Parent living with a young or disabled child for Medicaid community engagement"
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=242",
        "https://www.govinfo.gov/content/pkg/FR-2026-06-03/pdf/2026-11094.pdf#page=125",
    )
    documentation = (
        "A young or disabled child in the household names the parent's "
        "person_id in parent_1_id or parent_2_id, or the parent's "
        "own_children_in_household count must include a young child. "
        "We assume the parent provides some care regardless of who claims the child."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        age = person("age", period)
        young = age <= p.dependent_age_limit
        needs_care = young | person("is_disabled", period)
        named = linked_child_count(person, period, needs_care) > 0
        # Count everyone at home who could be an older child of this parent:
        # by age, or by a parent ID that names the parent whatever the age gap.
        # Assume that a larger count of own children includes a young child. It
        # may instead include a grown child closer in age who names no parent.
        first, second = co_resident_parent_indices(person, period)
        rows = np.arange(person.count)
        older = np.zeros(person.count, dtype=int)
        for member in household_member_indices(person):
            names_parent = (first[member] == rows) | (second[member] == rows)
            possible = names_parent | (age - age[member] >= PARENT_AGE_GAP)
            older += (member >= 0) & ~young[member] & possible
        own = person("own_children_in_household", period)
        return named | ((own > older) & person.household.any(young))
