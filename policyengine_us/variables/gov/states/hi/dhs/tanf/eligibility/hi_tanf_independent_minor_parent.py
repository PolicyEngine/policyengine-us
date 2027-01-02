from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.gov.states.hi.dhs.tanf._home import has_relative_at_home
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)

# Modeling assumption for units without parent information, not a legal age limit.
ASSUMED_PARENT_AGE_GAP = 12


class hi_tanf_independent_minor_parent(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF independent minor parent"
    definition_period = MONTH
    # HAR 17-656.1-2
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=4"
    )
    defined_for = StateCode.HI
    documentation = (
        "A parent under 18 who heads the household or is the head's spouse. By "
        "default, there must be no other adult relative at home except a spouse. "
        "With no adult, known parent or answer for the oldest minor, that minor stands for "
        "the parent when another child is at least 12 years younger. The 20% cut "
        "looks at each adult. A minor counts as an adult only as head of "
        "household. If no head is entered and the grant has only minor "
        "parents and their children, the cut applies only if a parent must "
        "work and is out of school."
    )

    def formula(person, period, parameters):
        age = person("age_in_month", period)
        adult = age >= 18
        other_adults = has_relative_at_home(person, adult)
        year = period.this_year
        answered = has_entry(person, "is_parent", period)
        # Another person's is_parent entry hides a child count or parent id here.
        known = (person("own_children_in_household", year) > 0) | (
            linked_child_count(person, year) > 0
        )
        parent = person("is_parent", year) | (~answered & known)
        inferred_parent = (
            ~answered
            & ~person.spm_unit.any(adult | parent)
            & (age == person.spm_unit.max(age))
            & (age - person.spm_unit.min(age) >= ASSUMED_PARENT_AGE_GAP)
        )
        return (age < 18) & ~other_adults & (parent | inferred_parent)
