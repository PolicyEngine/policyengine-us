from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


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
        "link or, if no parent IDs are supplied, an adult in the same family "
        "other than the child's spouse."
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
    inferred = linked | (~has_parent_ids(person, year) & (adults > adult_spouse))
    status = person("id_tafi_caretaker_status", period)
    return where(
        status == CaretakerStatus.UNKNOWN, inferred, status == CaretakerStatus.PRESENT
    )
