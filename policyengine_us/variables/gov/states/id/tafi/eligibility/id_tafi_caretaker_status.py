from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    possible_parent,
)

# The rules set no age for a parent. We assume at least this many years between a
# parent under 18 and the child, so that no younger sibling passes for a parent.
MINOR_PARENT_AGE_GAP = 12


class CaretakerStatus(Enum):
    UNKNOWN = "Unknown"
    PRESENT = "Present"
    ABSENT = "Absent"


class id_tafi_caretaker_status(Variable):
    value_type = Enum
    possible_values = CaretakerStatus
    default_value = CaretakerStatus.UNKNOWN
    entity = Person
    label = "Co-resident parent or caretaker relative for Idaho TAFI"
    documentation = (
        "Whether a co-resident parent or caretaker relative exercises care "
        "and control of this child. When unknown, use a co-resident parent "
        "link or an adult in the same family "
        "other than the child's spouse. If nobody in the family is an adult, "
        "a member at least 12 years older than a child without parent IDs "
        "counts as the parent. With exactly one parent ID, for an absent "
        "parent, the same age gap applies only to a family member with "
        "a child in the home unaccounted for by parent links."
    )
    definition_period = MONTH
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=10",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )


def has_tafi_caretaker(person, period, ages, adult_age):
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    linked = (first >= 0) | (second >= 0)
    adults = person.family.sum(ages >= adult_age)
    adult_spouse = (person.marital_unit.nb_persons() == 2) & (
        person.marital_unit.sum(ages) - ages >= adult_age
    )
    # A caretaker relative must be an adult (§ 010.04), a parent need not be (§ 010.11).
    first_entered = person("parent_1_id", year) != 0
    second_entered = person("parent_2_id", year) != 0
    no_ids = ~first_entered & ~second_entered
    one_absent = (first_entered ^ second_entered) & ~linked
    oldest_parent = person.family.max(where(possible_parent(person, year), ages, -1))
    minor_parent = (adults == 0) & (
        (no_ids & (person.family.max(ages) - ages >= MINOR_PARENT_AGE_GAP))
        | (one_absent & (oldest_parent - ages >= MINOR_PARENT_AGE_GAP))
    )
    inferred = linked | (adults > adult_spouse) | minor_parent
    status = person("id_tafi_caretaker_status", period)
    return where(
        status == CaretakerStatus.UNKNOWN, inferred, status == CaretakerStatus.PRESENT
    )
