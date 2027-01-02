import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.gov.states.va.dss.ccsp.va_ccsp_reimbursable_days import (
    payable_days,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def children_in_care(spm_unit, period):
    person = spm_unit.members
    attended = person("childcare_attending_days_per_month", period.this_year)
    # A child can be entered by payable days alone.
    return person("va_ccsp_child_eligible", period) & (
        (attended > 0) | (payable_days(person, period) > 0)
    )


def named_parents(spm_unit, period, adult, role):
    """Return named adults and units with a named parent for every child in care."""
    person = spm_unit.members
    year = period.this_year
    in_care = children_in_care(spm_unit, period)
    candidate = adult & (role == role.possible_values.NOT_STATED)
    units = spm_unit.members_entity_id
    named = np.zeros(person.count, dtype=bool)
    has_parent = np.zeros(person.count, dtype=bool)
    for index in co_resident_parent_indices(person, year):
        local = in_care & (index >= 0) & (units[index] == units) & candidate[index]
        named[index[local]] = True
        has_parent |= local
    return named, spm_unit.any(in_care) & ~spm_unit.any(in_care & ~has_parent)


def parent_activity(person, period, parameters):
    """Use a minor's own school answers, even when another person reports one."""
    year = period.this_year
    p = parameters(period).gov.states.va.dss.ccsp.activity
    student = person("is_full_time_student", year)
    unanswered = np.ones(person.count, dtype=bool)
    if has_input_for_period(person.simulation, "is_full_time_student", year):
        unanswered = ~entered_by_person(person, "is_full_time_student", year)
        # Core stores false for everybody without an entry once one person has
        # one. Work their answer out from the variable's own sources.
        attends = (
            person("is_full_time_college_student", year)
            | person("is_in_k12_school", year)
            | person("is_in_secondary_school", year)
        )
        student = np.where(unanswered, attends, student)
    if (period.start.year, period.start.month) >= (2023, 5):
        missing = unanswered & (person("age", year) < 18)
        in_school = True
        if has_input_for_period(person.simulation, "is_in_k12_school", year):
            entered = entered_by_person(person, "is_in_k12_school", year)
            # A false answer on K-12 school leaves college open.
            in_school = (
                ~entered
                | person("is_in_k12_school", year)
                | person("is_full_time_college_student", year)
            )
        student = np.where(missing, in_school, student)
        # Training that equals high school counts too.
        student |= missing & person("is_in_secondary_school", year)
    active = (person("weekly_hours_worked", year) >= p.min_hours_per_week) | student
    return active, active | person("is_disabled", year)


def uncovered_children(spm_unit, period, parameters, meets_requirement=None):
    """A resident minor parent's inactivity affects only their linked children."""
    person = spm_unit.members
    uncovered = np.zeros(person.count, dtype=bool)
    if (period.start.year, period.start.month) < (2023, 5):
        return uncovered
    year = period.this_year
    units = spm_unit.members_entity_id
    minor = person("age", year) < 18
    for index in co_resident_parent_indices(person, year):
        local = (index >= 0) & (units[index] == units) & minor[index]
        if not np.any(local):
            continue
        if meets_requirement is None:
            _, meets_requirement = parent_activity(person, period, parameters)
        uncovered |= local & ~meets_requirement[index]
    if np.any(uncovered):
        uncovered &= children_in_care(spm_unit, period)
        uncovered &= ~person.spm_unit("meets_ccdf_activity_test", year)
    return uncovered


def additional_activity_parents(spm_unit, period, member):
    """Return additional parents and the subset identified as linked minors."""
    person = spm_unit.members
    year = period.this_year
    age = person("age", year)
    units = spm_unit.members_entity_id
    in_care = children_in_care(spm_unit, period)
    first, second = co_resident_parent_indices(person, year)
    minor = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        local = in_care & (index >= 0) & (units[index] == units)
        minor[index[local]] = age[index[local]] < 18

    # A link consumes one child from the household count, even outside
    # this SPM unit or when the child has no attendance.
    remaining = person("own_children_in_household", year) - linked_child_count(
        person, year
    )
    if not np.any(remaining > 0):
        return minor, minor

    first_id = person("parent_1_id", year)
    second_id = person("parent_2_id", year)
    open_slot = (first_id == 0) | (second_id == 0)
    person_id = person("person_id", year)
    rows = np.arange(person.count)
    unresolved = np.zeros(person.count, dtype=bool)
    possible = np.zeros(person.count, dtype=int)
    alternatives = np.zeros(person.count, dtype=int)
    for child in household_member_indices(person):
        # A grown child or a child in another unit can explain the count.
        # A nonresident parent's ID still occupies a slot.
        # A duplicate ID may refer to this reporter without resolving to
        # them. Their count cannot reliably be allocated in that case.
        mentions = (first_id[child] == person_id) | (second_id[child] == person_id)
        unlinked = (first[child] != rows) & (second[child] != rows)
        unresolved |= (child >= 0) & (person_id != 0) & mentions & unlinked
        available = (child >= 0) & (age[child] < age) & open_slot[child] & unlinked
        possible += available
        alternatives += available & (~in_care[child] | (units[child] != units))
    required = (remaining > alternatives) & (remaining <= possible)
    counted = member & required & ~unresolved
    # The count can't say which other child is the minor's, so a counted
    # minor stays in the whole family's test.
    return minor | counted, minor & ~counted
