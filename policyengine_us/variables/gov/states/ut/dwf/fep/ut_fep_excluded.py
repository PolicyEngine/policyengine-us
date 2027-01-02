from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def family_child(person, period, parameters):
    p = parameters(period).gov.states.ut.dwf.fep.eligibility
    age = each_age_in_month(person, period)
    completion = person("ut_fep_school_completion_verified", period)
    answer = completion.possible_values
    secondary = person("is_in_secondary_school", period.this_year)
    student = (completion == answer.VERIFIED) | (
        (completion == answer.NOT_STATED) & secondary
    )
    return (age < p.child_age_limit) | ((age < p.student_age_limit) & student)


def family_parents(person, year, child):
    """Identify parents of this unit's children and units with open links."""
    unit = person.spm_unit
    units = unit.reference_entity.members_entity_id
    linked = np.zeros(person.count, dtype=int)
    for index in co_resident_parent_indices(person, year):
        local = child & (index >= 0) & (units[index] == units)
        np.add.at(linked, index[local], 1)

    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    open_slot = (first == 0) | (second == 0) | (first == second)
    incomplete = unit.any(child & open_slot)
    # A filled slot may name a stepparent. Subtract every known child
    # at home (including grown children and links in another unit).
    # Even one remaining child can establish parenthood in this unit.
    remaining = person("own_children_in_household", year) - linked_child_count(
        person, year
    )
    available = unit.sum(child) - linked
    resident = unit.any(linked > 0)
    # own_children_in_household counts children living at home. A count
    # above the possible grown children must include a minor.
    age = person("age", year)
    person_id = person("person_id", year)
    grown = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        grown += (
            (member >= 0)
            & ~(child[member] & (units[member] == units))
            & (age - age[member] >= PARENT_AGE_GAP)
            & open_slot[member]
            & (first[member] != person_id)
            & (second[member] != person_id)
        )
    inferred = resident & (remaining > 0) & (remaining <= available + grown)

    # Without a resident link, retain the count-only caretaker rule.
    youngest = unit.min(where(child, np.inf, age))
    count_only = (
        ~resident
        & incomplete
        & (remaining > 0)
        & (age - youngest < PARENT_AGE_GAP)
        & (person.household.min(units) == person.household.max(units))
    )
    return ~child & ((linked > 0) | inferred | count_only), incomplete


class ut_fep_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Utah FEP assistance unit size and income"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac04_04.pdf#page=143"
    defined_for = StateCode.UT

    def formula_2008_01_01(person, period, parameters):
        # R986-200-205(1). Keep parents and their spouses. Without a
        # resident parent, retain the existing treatment of caretakers.
        year = period.this_year
        child = family_child(person, period, parameters)
        unit = person.spm_unit
        parent, incomplete = family_parents(person, year, child)
        count = person("own_children_in_household", year)
        # Even two resident IDs can name a parent and a stepparent.
        # Preserve the potential parent when their count is missing.
        answered = reported(person, "own_children_in_household", year)
        outside = (
            ~child
            & unit.any(parent)
            & ~person.marital_unit.any(parent)
            & answered
            & (~incomplete | (count == 0))
        )
        return person("ut_fep_left_out_for_ssi", period) | outside
