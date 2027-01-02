from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def left_out_as_student(person, period):
    """A student whom SNAP leaves out, with their savings (7 CFR 273.11(d)).

    The model takes a student with a return of their own beside a child under six for
    the child's caregiver. Without a child of their own or an entry of
    meets_snap_parent_exception nothing shows that, so they count as left out
    here. An entry of is_snap_ineligible_student decides for the person who has it.
    """
    year = period.this_year
    own_child = (person("own_children_in_household", year) > 0) | (
        linked_child_count(person, year) > 0
    )
    can_get_snap = person("meets_snap_non_parent_student_exception", period) | (
        person("meets_snap_parent_exception", period)
        & (own_child | entered_by_person(person, "meets_snap_parent_exception", period))
    )
    left_out = person("is_snap_higher_ed_student", year) & ~can_get_snap
    name = "is_snap_ineligible_student"
    if not has_input_for_period(person.simulation, name, period):
        return left_out
    return where(
        entered_by_person(person, name, period), person(name, period), left_out
    )
