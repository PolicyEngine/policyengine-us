from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def _family_links(spm_unit, year, child, filer):
    """Read parents and grandparents from the ids of the children in care."""
    person = spm_unit.members
    units = spm_unit.members_entity_id
    first, second = (
        np.where((index >= 0) & (units[index] == units), index, -1)
        for index in co_resident_parent_indices(person, year)
    )
    named = np.zeros(person.count, dtype=bool)
    beside_filer = np.zeros(person.count, dtype=bool)
    for own, other in ((first, second), (second, first)):
        named[own[child & (own >= 0)]] = True
        pair = child & (own >= 0) & (other >= 0) & filer[other]
        beside_filer[own[pair]] = True
    # Both ids of a child must name people of this family. One id alone
    # shows no second parent. Nobody under 18 counts as a second parent here.
    second_parent = beside_filer & ~filer & ~person("is_child", year)
    elder = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        elder[index[named & (index >= 0)]] = True
    elder = elder & filer & ~named
    # The husband or wife on a grandparent's return goes with them.
    grandparent = filer & ~named & person.tax_unit.any(elder)
    unknown = spm_unit.any(child & (first < 0) & (second < 0))
    return named, second_parent, grandparent & ~spm_unit.project(unknown)


def _may_be_active(person, period, hours_worked):
    """Entries that leave open whether a claimed parent meets the test."""
    year = period.this_year
    unsettled = (
        person("is_in_work_program", period)
        | (person("weekly_snap_work_program_hours", year) > 0)
        | person.spm_unit("meets_ccdf_activity_test", year)
        | person.spm_unit("is_tanf_enrolled", period)
    )
    for name in (
        "is_full_time_college_student",
        "is_part_time_college_student",
        "is_in_secondary_school",
        "four_year_college_student",
        "technical_institution_student",
        "is_snap_work_incentive_student",
        "is_permanently_and_totally_disabled",
        "is_incapable_of_self_care",
    ):
        unsettled = unsettled | person(name, year)
    has_work = np.zeros(person.count, dtype=bool)
    for name in (
        "employment_income_before_lsr",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
        "farm_operations_income",
        "partnership_self_employment_net_earnings",
        "hours_worked_last_week",
    ):
        has_work = has_work | (person(name, year) != 0)
    return unsettled | (has_work & (hours_worked == 0))


def _counts_child_in_care(person, year, child, named, filer):
    """Claimed adults whose own child count has to include a child in care.

    The count is higher than the children whose ids name the adult and the
    other children at home who could be meant. A child whose two ids are
    both entered isn't open to a third parent.
    """
    index = np.arange(person.count)
    age = person("age", year)
    first, second = co_resident_parent_indices(person, year)
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    others = np.zeros(person.count, dtype=int)
    in_care = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        possible = (
            (member >= 0)
            & (member != index)
            & open_slot[member]
            & (age - age[member] >= PARENT_AGE_GAP)
            & (first[member] != index)
            & (second[member] != index)
        )
        others += possible & ~child[member]
        in_care |= possible & child[member]
    left = person("own_children_in_household", year) - linked_child_count(person, year)
    adult = ~person("is_child", year) & ~named & ~filer
    return adult & in_care & (left > others)


class ri_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Rhode Island CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.RI
    reference = (
        "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.4",
        "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.2",
        "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.6.2",
        "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.6.4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.ccap.activity_requirements
        person = spm_unit.members
        year = period.this_year
        filer = person("is_tax_unit_head_or_spouse", year)
        hours_worked = person("weekly_hours_worked", year)
        is_student = person("is_full_time_student", year)
        active = (hours_worked >= p.weekly_hours) | is_student
        # The rule stands in this wording since July 29, 2024.
        if (period.start.year, period.start.month) < (2024, 8):
            return spm_unit.sum(filer & ~active) == 0

        child = person("ri_ccap_eligible_child", period)
        named, second_parent, grandparent = _family_links(spm_unit, year, child, filer)
        # A grandparent isn't a parent. If one is left out, every parent whom
        # the children in care name is asked.
        released = grandparent & ~active
        inactive_parent = (
            _counts_child_in_care(person, year, child, named, filer)
            & ~active
            & ~_may_be_active(person, period, hours_worked)
        )
        released = released & ~spm_unit.project(spm_unit.any(inactive_parent))
        any_released = spm_unit.project(spm_unit.any(released))
        asked = (
            (filer & ~released)
            | (named & any_released)
            | (second_parent & ~_may_be_active(person, period, hours_worked))
        )
        # Section 4.6.4(A)(1)(a) excuses one parent of two, or an only parent.
        # So nobody else may lack an activity. An adult who isn't asked could
        # be the second parent. Then somebody on the same return has to be
        # active.
        idle = (asked | second_parent) & ~active
        one_idle = spm_unit.project(spm_unit.sum(idle) == 1)
        other_adult = (person("age", year) >= 18) & ~asked & ~released
        nobody_else = spm_unit.project(~spm_unit.any(other_adult))
        beside_active = person.tax_unit.any(asked & active)
        excused = person("is_disabled", year) & one_idle & (nobody_else | beside_active)
        return ~spm_unit.any(asked & ~active & ~excused)
