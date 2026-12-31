from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ccap.eligibility.me_ccap_outside_family import (
    monthly_status,
)
from policyengine_us.variables.gov.states.me.dhhs.ccap.eligibility.me_ccap_guardian import (
    MECCAPGuardian,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
    linked_child_count,
    possible_parent,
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
            older_chart = parameters(
                period
            ).gov.states.me.dhhs.ccap.income.use_parent_ids
            both = (first != 0) & (second != 0) & (first != second)
            independent |= reliable & absent & (foster | (older_chart & both))

        outside = monthly_status(person, period, "me_ccap_outside_family")
        if period.start.date >= date(2019, 11, 26):
            # §1(58) includes stepparents. An unexplained count identifies
            # this child only when nobody else could be the adult's child.
            year = period.this_year
            guardian = person("me_ccap_guardian", year) == MECCAPGuardian.YES
            unlinked = person("own_children_in_household", year) > linked_child_count(
                person, year
            )
            parent = (
                possible_parent(person, year) & unlinked & ~child & ~outside & ~guardian
            )
            only_pair = person.household.sum(np.ones(person.count)) == 2
            independent &= ~(only_pair & person.spm_unit.any(parent))

        children_only = person.spm_unit.any(child) & ~person.spm_unit.any(
            child & ~independent
        )
        return ~outside & (~children_only | child)
