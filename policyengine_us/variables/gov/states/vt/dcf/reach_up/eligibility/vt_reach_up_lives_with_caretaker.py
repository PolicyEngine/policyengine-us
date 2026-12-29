from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
)


class vt_reach_up_lives_with_caretaker(Variable):
    value_type = bool
    entity = Person
    label = (
        "Vermont Reach Up child living with a parent or caretaker in the benefit unit"
    )
    documentation = (
        "Use the SPM unit for the Reach Up unit. Supply false for a minor parent "
        "receiving independent benefits and true for a child living with an eligible "
        "substitute caretaker. For a teenage parent living with their own parent in "
        "the unit, supply that parent’s ID or set this input to true."
    )
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=34"

    def formula(person, period, parameters):
        return caretaker_relationship(person, period)


def caretaker_relationship(person, period):
    year = period.this_year
    unit = person.spm_unit.reference_entity.members_entity_id
    with_parent = np.zeros(person.count, dtype=bool)
    parent_in_household = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, year):
        parent_in_household |= parent >= 0
        with_parent |= (parent >= 0) & (unit[parent] == unit)

    # A known parent or partner is not a presumed child. With no
    # links, two close-in-age adults or teens may be co-parents.
    # Use the household parent-gap convention for an inferred caretaker.
    partner = person.marital_unit.nb_persons() == 2
    parent = person("is_parent", year)
    age = person("age_in_month", period)
    oldest = person.spm_unit.max(age)
    possible_parent = age - person.spm_unit.min(age) >= PARENT_AGE_GAP
    possible_peer = oldest - age < PARENT_AGE_GAP
    ambiguous = possible_parent & possible_peer
    fallback = (age < oldest) & ~partner & ~parent & ~ambiguous
    return where(parent_in_household, with_parent, fallback)
