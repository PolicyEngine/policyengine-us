from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


# A modeling assumption, not a legal age gap. As in DC TANF, allow for a
# grown child at least 15 years younger. In 2023, 1,766 of 3,596,017 births
# were to mothers under 15 (National Vital Statistics Reports, p. 16).
# https://www.cdc.gov/nchs/data/nvsr/nvsr74/nvsr74-1.pdf#page=16
PARENT_AGE_GAP = 15


def remaining_own_children(person, period, child):
    """Reported children beyond named children and possible grown children."""
    first, second = co_resident_parent_indices(person, period)
    age = person("age", period)
    index = np.arange(person.count)
    accounted = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        named = (first[member] == index) | (second[member] == index)
        grown = ~child[member] & (age >= age[member] + PARENT_AGE_GAP)
        accounted += (member >= 0) & (named | grown)
    return person("own_children_in_household", period) - accounted


class hi_ccap_is_dependent_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.HI
    label = "Hawaii CCAP dependent parent subject to the activity test"
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=16",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=21",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=20",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap.age
        child = person("age", period) < p.protective_child_limit
        dependent = ~person("is_tax_unit_head_or_spouse", period)
        first, second = co_resident_parent_indices(person, period)
        index = np.arange(person.count)
        open_slot = (person("parent_1_id", period) == 0) | (
            person("parent_2_id", period) == 0
        )
        in_care = person("childcare_hours_per_week", period) > 0
        named_parent = np.zeros(person.count, dtype=bool)
        named_in_care = np.zeros(person.count, dtype=bool)
        unassigned = np.zeros(person.count, dtype=int)
        other_in_care = np.zeros(person.count, dtype=bool)
        unknown_in_care = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.spm_unit):
            # A dependent minor cannot be their own possible child.
            minor = (member >= 0) & (member != index) & child[member]
            named = (first[member] == index) | (second[member] == index)
            named_parent |= minor & named
            named_in_care |= minor & named & in_care[member]
            possible = minor & ~named & open_slot[member]
            unassigned += possible
            unknown_in_care |= possible & in_care[member]
            other_in_care |= minor & ~named & ~open_slot[member] & in_care[member]

        # A partial count cannot identify which of several children is theirs.
        remaining = remaining_own_children(person, period, child)
        covers_all = (unassigned > 0) & (remaining >= unassigned)
        adult_parent = (
            (named_parent | covers_all)
            & ~other_in_care
            & (~unknown_in_care | covers_all)
        )
        # HAR 17-798.3-6(b) and -9(b)(3)(I): the adult applies, but the
        # minor must participate when care is needed for their own child.
        minor_parent = named_in_care | (covers_all & unknown_in_care)
        return dependent & where(child, minor_parent, adult_parent)
