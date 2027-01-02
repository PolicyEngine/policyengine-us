from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_excluded_non_parent_adult import (
    may_be_unnamed_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def established_stepparent(person, period, child):
    """Does the count require a stepchild with two absent parents?"""
    spare = person("own_children_in_household", period) - linked_child_count(
        person, period
    )
    adult = ~child & (spare > 0)
    if not np.any(adult):
        return adult
    age = person("age", period)
    unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    own = np.arange(person.count)
    first_id = person("parent_1_id", period)
    second_id = person("parent_2_id", period)
    absent = (
        (first_id != 0)
        & (second_id != 0)
        & (first_id != second_id)
        & (first < 0)
        & (second < 0)
    )
    alternatives = np.zeros(person.count, dtype=int)
    stepchildren = np.zeros(person.count, dtype=int)
    # WF-104 includes stepparents. The age gap is only an inference:
    # when the child is the sole other resident, the count identifies them.
    sole_child = (person.household.nb_persons() == 2) & (spare == 1)
    for member in household_member_indices(person):
        candidate = (
            adult
            & (member >= 0)
            & ((age - age[member] >= PARENT_AGE_GAP) | (sole_child & child[member]))
            & (first[member] != own)
            & (second[member] != own)
        )
        # Each grown child or child elsewhere can explain only one count.
        # A child already living with a named parent does not establish
        # that an unrelated second adult is a stepparent.
        in_unit = child[member] & (unit[member] == unit)
        alternatives += candidate & ~in_unit
        stepchildren += candidate & in_unit & absent[member]
    remaining = spare - alternatives
    return (remaining > 0) & (remaining <= stepchildren)


class nc_tanf_non_parent_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Identified North Carolina Work First non-parent caretaker or spouse"
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2"
    )

    # The age limit for children starts in 1997, as the program does.
    def formula_1997(person, period, parameters):
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        age = person("age", period)
        child = (age < age_limit) | person("nc_tanf_pupil_of_18", period)
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        # An open parent ID can account for an own child even when the
        # adult also reports raising a grandchild.
        possible = may_be_unnamed_parent(person, period, child)
        grandparent = person("is_grandparent_raising_grandchild", period)
        count = person("own_children_in_household", period)
        linked = linked_child_count(person, period)
        # A parent flag can describe children outside the home. An explicit
        # zero rules out an inferred relationship, never a named parent.
        entered = reported(person, "own_children_in_household", period)
        parent &= ~(grandparent & entered & (count == 0) & (linked == 0))
        # One blank ID and a parent flag do not establish that a marked
        # grandparent has a resident own child. Keep WF-114 I's caretaker
        # exclusion unless a count or a resident parent link establishes it.
        open_slots = person.spm_unit.sum(
            child & (person("parent_1_id", period) == 0)
        ) + person.spm_unit.sum(child & (person("parent_2_id", period) == 0))
        own_child = (count > linked) | (
            grandparent
            & person("is_parent", period)
            & ~entered
            & (linked == 0)
            & (person.spm_unit.sum(child) >= 2)
            & (open_slots != 1)
        )
        stepparent = established_stepparent(person, period, child)
        parent_or_spouse = person.marital_unit.any(
            parent | (own_child & possible) | stepparent
        )
        # A relative and their spouse leave together unless either is a parent.
        marked = person.marital_unit.any(grandparent)
        identified = marked | person.marital_unit.any(~child & ~possible)
        return ~child & person.spm_unit.any(child) & ~parent_or_spouse & identified
