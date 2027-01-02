from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ccap.eligibility.me_ccap_outside_family import (
    monthly_status,
)
from policyengine_us.variables.gov.states.me.dhhs.ccap.eligibility.me_ccap_guardian import (
    MECCAPGuardian,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
    possible_parent,
)


def _own_child_needed(person, year, child, outside):
    # CCSP §1(58) includes stepparents. A household count can also cover
    # children outside the assistance unit, including grown children.
    own = person("own_children_in_household", year)
    adult = person("is_adult", year) & ~outside & (own > 0)
    if not np.any(adult):
        return adult
    first, second = co_resident_parent_indices(person, year)
    age = person("age", year)
    rows = np.arange(person.count)
    units = person.spm_unit.reference_entity.members_entity_id
    alternatives = np.zeros(person.count, dtype=int)
    candidates = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        named = (first[member] == rows) | (second[member] == rows)
        target = (member >= 0) & child[member] & (units[member] == units)
        gap = age - age[member]
        candidates += target & (gap >= PARENT_AGE_GAP)
        # Even a younger partner can account for an unlinked child.
        alternatives += (member >= 0) & ~target & (named | (gap > 0))
    eligible = person.spm_unit.sum(child)
    return person.spm_unit.any(
        adult
        & (eligible > 0)
        & (candidates == eligible)
        & (own - alternatives >= eligible)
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
        return _family_members(person, period, parameters, use_counts=False)

    def formula_2020_01_01(person, period, parameters):
        return _family_members(person, period, parameters, use_counts=True)


def _family_members(person, period, parameters, use_counts):
    child = person("me_ccap_eligible_child", period)
    outside = monthly_status(person, period, "me_ccap_outside_family")
    older_chart = parameters(period).gov.states.me.dhhs.ccap.income.use_parent_ids
    foster = monthly_status(person, period, "is_in_foster_care")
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

    year = period.this_year
    if period.start.date >= date(2019, 11, 26):
        # §1(58) includes stepparents. An unexplained count identifies
        # this child only when nobody else could be the adult's child.
        guardian = person("me_ccap_guardian", year) == MECCAPGuardian.YES
        unlinked = person("own_children_in_household", year) > linked_child_count(
            person, year
        )
        parent = (
            possible_parent(person, year) & unlinked & ~child & ~outside & ~guardian
        )
        only_pair = person.household.sum(np.ones(person.count)) == 2
        independent &= ~(only_pair & person.spm_unit.any(parent))
        if use_counts and older_chart:
            # In a larger home the count must cover every eligible child.
            independent &= foster | ~_own_child_needed(
                person, year, child, outside | guardian
            )
    children_only = person.spm_unit.any(child) & ~person.spm_unit.any(
        child & ~independent
    )
    if (
        use_counts
        and older_chart
        and parameters(
            f"{period.start.year}-12-01"
        ).gov.states.me.dhhs.ccap.income.use_parent_ids
    ):
        # §3.C.2: the schedule shows which child is in care. The count
        # and parent entries show that the children are wards.
        own = person("own_children_in_household", year)
        unlinked = person.spm_unit.any(own > linked_child_count(person, year))
        hours = person("childcare_hours_per_week", year)
        in_care = child & (hours > 0)
        no_care = (
            (hours == 0)
            & (person("childcare_hours_per_day", year) == 0)
            & (person("childcare_days_per_week", year) == 0)
        )
        resolved = ~person.spm_unit.any(child & ~in_care & ~no_care)
        one_in_care = resolved & (person.spm_unit.sum(in_care) == 1)
        child = child & (unlinked | ~one_in_care | in_care)
    return ~outside & (~children_only | child)
