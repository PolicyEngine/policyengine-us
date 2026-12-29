from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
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
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.student
        return caretaker_relationship(person, period, limit)


def caretaker_relationship(person, period, federal_limit):
    year = period.this_year
    unit = person.spm_unit.reference_entity.members_entity_id
    with_parent = np.zeros(person.count, dtype=bool)
    linked_parent = np.zeros(person.count, dtype=bool)
    parent_in_household = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, year):
        linked_parent[parent[parent >= 0]] = True
        parent_in_household |= parent >= 0
        with_parent |= (parent >= 0) & (unit[parent] == unit)

    # A known parent or partner is not a presumed child. With no
    # links, two close-in-age adults or teens may be co-parents.
    # Use the household parent-gap convention for an inferred caretaker.
    age = person("age_in_month", period)
    # A shared marital unit alone is weak evidence for a child under 16.
    partner = (age >= 16) & (person.marital_unit.nb_persons() == 2)
    own_child = person("own_children_in_household", year) > 0
    parent = person("is_parent", year) | own_child | linked_parent
    oldest = person.spm_unit.max(age)
    possible_parent = age - person.spm_unit.min(age) >= PARENT_AGE_GAP
    possible_peer = oldest - age < PARENT_AGE_GAP
    ambiguous = possible_parent & possible_peer
    fallback = (age < oldest) & ~partner & ~parent & ~ambiguous
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    household_partner = person("is_unmarried_partner_of_household_head", year) | person(
        "is_household_spouse", year
    )
    household_head = person("is_household_head", year)
    partner_of_head = household_head & person.household.any(household_partner)
    fallback &= ~(household_partner | partner_of_head)
    # Beyond the federal limit, require additional support and check tax roles.
    tax_partner = np.zeros(person.count, dtype=bool)
    supported = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        older = (member >= 0) & (age[member] > age)
        same_return = older & (tax_unit[member] == tax_unit)
        tax_partner |= same_return & ((head & spouse[member]) | (spouse & head[member]))
        supported |= same_return & dependent & head[member]
        supported |= older & own_child[member] & (age[member] - age >= PARENT_AGE_GAP)
    fallback &= (age < federal_limit) | (supported & ~tax_partner)
    return where(parent_in_household, with_parent, fallback)
