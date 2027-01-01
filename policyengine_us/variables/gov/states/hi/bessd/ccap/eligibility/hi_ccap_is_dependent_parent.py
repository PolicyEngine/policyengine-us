from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


# A modeling assumption, not a legal age gap. As in DC TANF, allow for a
# grown child at least 15 years younger. In 2023, 1,766 of 3,596,017 births
# were to mothers under 15 (National Vital Statistics Reports, p. 16).
# https://www.cdc.gov/nchs/data/nvsr/nvsr74/nvsr74-1.pdf#page=16
PARENT_AGE_GAP = 15


def remaining_own_children(person, period, child):
    """Reported children beyond named children and possible grown children.

    A grown person whose entries name both parents counts only as the child
    of those two and of their husbands or wives, who can report a stepchild
    if they are at least PARENT_AGE_GAP years older.
    """
    first, second = co_resident_parent_indices(person, period)
    open_slot = (person("parent_1_id", period) == 0) | (
        person("parent_2_id", period) == 0
    )
    age = person("age", period)
    index = np.arange(person.count)
    filer = person("is_tax_unit_head_or_spouse", period)
    caretaker = (linked_child_count(person, period, child) > 0) | (
        filer & person.tax_unit.any(child)
    )
    unit = person.spm_unit.reference_entity.members_entity_id
    other_parents = np.zeros(person.count, dtype=bool)
    accounted = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        at_home = member >= 0
        named = at_home & ((first[member] == index) | (second[member] == index))
        stepparent = person.marital_unit.any(named) | (
            filer & person.tax_unit.any(named & filer)
        )
        grown = (
            ~child[member]
            & (open_slot[member] | stepparent)
            & (age >= age[member] + PARENT_AGE_GAP)
        )
        accounted += named | (at_home & grown)
        # A caretaker who names two other parents cannot explain this
        # adult's count. That alone does not link the adult to the minor.
        other_parents |= (
            at_home
            & (unit[member] == unit)
            & caretaker[member]
            & ~child[member]
            & ~open_slot[member]
            & ~named
            & ~stepparent
            & (age >= age[member] + PARENT_AGE_GAP)
        )
    reported = person("own_children_in_household", period)
    unresolved = other_parents & (reported == 1) & (accounted == 0)
    return where(unresolved, 0, reported - accounted)


class hi_ccap_is_dependent_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.HI
    label = "Hawaii CCAP dependent parent of all children in care"
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=20",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap.age
        child = person("age", period) < p.protective_child_limit
        dependent = ~child & ~person("is_tax_unit_head_or_spouse", period)
        first, second = co_resident_parent_indices(person, period)
        index = np.arange(person.count)
        open_slot = (person("parent_1_id", period) == 0) | (
            person("parent_2_id", period) == 0
        )
        in_care = person("childcare_hours_per_week", period) > 0
        named_parent = np.zeros(person.count, dtype=bool)
        unassigned = np.zeros(person.count, dtype=int)
        other_in_care = np.zeros(person.count, dtype=bool)
        unknown_in_care = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.spm_unit):
            minor = (member >= 0) & child[member]
            named = (first[member] == index) | (second[member] == index)
            named_parent |= minor & named
            possible = minor & ~named & open_slot[member]
            unassigned += possible
            unknown_in_care |= possible & in_care[member]
            other_in_care |= minor & ~named & ~open_slot[member] & in_care[member]

        # A partial count cannot identify which of several children is theirs.
        remaining = remaining_own_children(person, period, child)
        covers_all = (unassigned > 0) & (remaining >= unassigned)
        return (
            dependent
            & (named_parent | covers_all)
            & ~other_in_care
            & (~unknown_in_care | covers_all)
        )
