from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    possible_parent,
)


def _own_child_needed(person, year, child, outside):
    # CCSP §1(58) includes stepparents. A household count can also cover
    # children outside the assistance unit, including grown children.
    own = person("own_children_in_household", year)
    adult = person("is_adult", year) & ~outside & (own > 0)
    if not np.any(adult):
        return adult
    parent = adult & possible_parent(person, year)
    first, second = co_resident_parent_indices(person, year)
    age = person("age", year)
    rows = np.arange(person.count)
    units = person.spm_unit.reference_entity.members_entity_id
    alternatives = np.zeros(person.count, dtype=int)
    candidate = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        named = (first[member] == rows) | (second[member] == rows)
        younger = (member >= 0) & (age - age[member] >= PARENT_AGE_GAP)
        target = child[member] & (units[member] == units)
        candidate |= younger & target
        alternatives += (member >= 0) & (named | (younger & ~target))
    return (person.spm_unit.sum(child) == 1) & person.spm_unit.any(
        parent & candidate & (own > alternatives)
    )


class me_ccap_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the child's Maine CCAP family"
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=15",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf",
    )

    def formula(person, period, parameters):
        child = person("me_ccap_eligible_child", period)
        outside = person("me_ccap_outside_family", period)
        older_chart = parameters(period).gov.states.me.dhhs.ccap.income.use_parent_ids
        foster = person("is_in_foster_care", period)
        first = person("parent_1_id", period.this_year)
        second = person("parent_2_id", period.this_year)
        linked = (first != 0) | (second != 0)
        independent = foster & ~linked
        # Without an entry for this year, person_id is a row number that changes
        # with batch order. Partial inputs leave zeroes in the other households.
        if has_input_for_period(person.simulation, "person_id", period.this_year):
            ids = person("person_id", period.this_year)
            rows = np.arange(person.count)
            invalid = ids == 0
            absent = linked.copy()
            for member in household_member_indices(person):
                present = member >= 0
                other = ids[member]
                invalid |= present & (member != rows) & (other == ids)
                absent &= ~(present & ((first == other) | (second == other)))
            reliable = ~person.household.any(invalid)
            # The older chart also covers adults acting in loco parentis.
            both = (first != 0) & (second != 0) & (first != second)
            independent |= reliable & absent & (foster | (older_chart & both))

        independent = independent & ~_own_child_needed(
            person, period.this_year, child, outside
        )
        children_only = person.spm_unit.any(child) & ~person.spm_unit.any(
            child & ~independent
        )
        if older_chart:
            # §3.C.2 treats each ward separately. Only a unique schedule
            # identifies whose family and cap go with the unit's bill.
            year = period.this_year
            hours = person("childcare_hours_per_week", year)
            in_care = child & (hours > 0)
            no_care = (
                (hours == 0)
                & (person("childcare_hours_per_day", year) == 0)
                & (person("childcare_days_per_week", year) == 0)
            )
            resolved = ~person.spm_unit.any(child & ~in_care & ~no_care)
            one_in_care = resolved & (person.spm_unit.sum(in_care) == 1)
            child = child & (~one_in_care | in_care)
        return ~outside & (~children_only | child)
