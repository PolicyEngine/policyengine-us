from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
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
        age = person("age", year)
        child = family_child(person, period, parameters)
        unit = person.spm_unit
        units = unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        indices = co_resident_parent_indices(person, year)
        for index in indices:
            local = child & (index >= 0) & (units[index] == units)
            linked[index[local]] = True

        # As in ut_fep_all_adults_in_case, a count could refer to a
        # younger adult. Don't infer a parent from an ambiguous count.
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        incomplete = unit.any(
            child & ((first == 0) | (second == 0) | (first == second))
        )
        # A filled slot can name a nonresident or a stepparent. A count
        # covering every child leaves no choice of which children it means.
        one_resident = (indices[0] >= 0) ^ (indices[1] >= 0)
        children = unit.sum(child)
        absent = unit.any(child & one_resident) & (children == 1)
        count = person("own_children_in_household", year)
        youngest = unit.min(where(child, np.inf, age))
        inferred = (
            (incomplete | absent | ((count == children) & unit.any(linked)))
            & (count > linked_child_count(person, year))
            & (age - youngest < PARENT_AGE_GAP)
            & (person.household.min(units) == person.household.max(units))
        )
        parent = ~child & (linked | inferred)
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
