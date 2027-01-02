import numpy as np
from policyengine_us.model_api import where
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.eligibility.mi_ccap_child_income_waived import (
    _filing_apart,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def has_need_reason(person, period, parameters):
    """Work, approved study or protective services (BEM 703 pp. 5-14)."""
    year = period.this_year
    reason = (
        (person("weekly_hours_worked_before_lsr", year) > 0)
        | person("is_full_time_student", year)
        | person("receives_or_needs_protective_services", year)
    )
    # Approved hours of part-time study or training count too, as in
    # mi_ccap_activity_eligible (BEM 703 pp. 9-12).
    p = parameters(period).gov.states.mi.mdhhs.ccap.authorized_hours
    if p.school_hours_count:
        reason = reason | (person("mi_ccap_weekly_school_hours", year) > 0)
    return reason


def _entered_in_group(person, period):
    """People whom an entry of false keeps in the program group.

    As in mi_ccap_authorized_hours, it stands for a legal guardian or foster
    parent, whom BEM 703 p. 4 asks for a reason too.
    """
    name = "mi_ccap_is_outside_program_group"
    return reported(person, name, period) & ~person(name, period)


def _or_entered_spouse(person, year, condition):
    """Whether somebody or a spouse whom an entry names meets a condition.

    An entry shows a couple on two returns if the unit has one household head
    and one household spouse, or if a married family has just two adults.
    """
    unit = person.spm_unit
    head = person("is_household_head", year)
    partner = person("is_household_spouse", year)
    pair = (head | partner) & (unit.sum(head) == 1) & (unit.sum(partner) == 1)
    family = person.family
    adult = person("age", year) >= 18
    married = adult & family("is_married", year) & (family.sum(adult) == 2)
    return (
        condition
        | (pair & unit.any(pair & condition))
        | (married & family.any(married & condition))
    )


def _may_have_need_reason(person, period):
    """Whether entries leave open that a parent has a need reason."""
    year = period.this_year
    # Study or training, a disability and treatment (BEM 703 pp. 6-12). Another
    # family's direct entry of is_full_time_student or social_security_disability
    # stores zero here, so the school entry and the reported amount count too.
    signs = [
        person(name, year) > 0
        for name in (
            "is_full_time_college_student",
            "is_part_time_college_student",
            "is_in_secondary_school",
            "is_in_k12_school",
            "four_year_college_student",
            "technical_institution_student",
            "weekly_snap_work_program_hours",
            "is_disabled",
            "is_blind",
            "is_incapable_of_self_care",
            "is_permanently_and_totally_disabled",
            "social_security_disability",
            "social_security_disability_reported",
        )
    ] + [
        person(name, period)
        for name in (
            "is_in_work_program",
            "is_snap_work_program_participant",
            "is_in_substance_use_treatment_program",
            "receives_ssi",
        )
    ]
    has_pay = (
        (person("employment_income_before_lsr", year) > 0)
        | (person("self_employment_income_before_lsr", year) != 0)
        | (person("sstb_self_employment_income_before_lsr", year) != 0)
    )
    no_hours = person("weekly_hours_worked_before_lsr", year) == 0
    return np.any(signs, axis=0) | (has_pay & no_hours)


def names_idle_parent(person, period, asked, has_need_reason):
    """Children in care who name a parent without a need reason.

    Their other parent is asked, or lives elsewhere while another child is in
    care too. An enrolled family keeps its aid until the certification ends
    (BEM 703 p. 1).
    """
    year = period.this_year
    units = person.spm_unit.reference_entity.members_entity_id
    in_care = person("mi_ccap_child_in_care", period)
    first, second = co_resident_parent_indices(person, year)
    idle = ~asked & ~has_need_reason & ~_may_have_need_reason(person, period)
    idle &= person("age", year) >= 18
    idle &= ~person.spm_unit("mi_ccap_enrolled", period)
    id_1 = person("parent_1_id", year)
    id_2 = person("parent_2_id", year)
    both_ids = (id_1 != 0) & (id_2 != 0) & (id_1 != id_2)
    found = np.zeros(person.count, dtype=bool)
    lone = np.zeros(person.count, dtype=bool)
    for own, other in ((first, second), (second, first)):
        mine = in_care & (own >= 0) & (units[own] == units) & idle[own]
        found |= mine & (other >= 0) & (units[other] == units) & asked[other]
        lone |= mine & both_ids & (other < 0)
    # BEM 703 p. 4 asks the parents separately for each child. Without another
    # child in care the family keeps its aid, because the entries don't show
    # whether a working relative is the guardian.
    beside = person.spm_unit.any(in_care & ~lone)
    return found | (lone & beside)


def lacks_need_reason_by_child(spm_unit, period, head_or_spouse, has_need_reason):
    """People who end the unit's aid because a need reason is missing (BEM 703 p. 4)."""
    year = period.this_year
    person = spm_unit.members
    units = person.spm_unit.reference_entity.members_entity_id
    in_care = person("mi_ccap_child_in_care", period)
    first, second = co_resident_parent_indices(person, year)
    named = np.zeros(person.count, dtype=bool)
    at_home = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        valid = (index >= 0) & (units[index] == units)
        named[index[in_care & valid]] = True
        at_home |= valid
    # Both ids entered and one of them at home: the child's parents are known.
    both_ids = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    settled = spm_unit.any(in_care) & ~spm_unit.any(in_care & ~(both_ids & at_home))
    filing_apart = _filing_apart(person, year, head_or_spouse, first, second)
    belongs = (
        _or_entered_spouse(person, year, named)
        | person.marital_unit.any(named)
        | (head_or_spouse & person.tax_unit.any(named & head_or_spouse))
        | (filing_apart & person.spm_unit.any(filing_apart & named))
    )
    outside = person("mi_ccap_is_outside_program_group", period)
    belongs |= _entered_in_group(person, period)
    leaves = outside | (spm_unit.project(settled) & ~belongs)
    # Keep the original test if no head or spouse would remain.
    remains = spm_unit.any(head_or_spouse & ~leaves)
    asked = head_or_spouse & where(spm_unit.project(remains), ~leaves, True)
    # A parent claimed as a dependent needs a reason too. The unit loses its aid
    # only if every child in care names such a parent. Otherwise
    # mi_ccap_eligible_child leaves out the children who do.
    names_idle = names_idle_parent(person, period, asked, has_need_reason)
    spared = spm_unit.any(in_care & ~names_idle)
    return (asked & ~has_need_reason) | (names_idle & ~spm_unit.project(spared))


def own_parents_have_need_reason(person, period, has_need_reason):
    """Check each child in care against resident parents and stepparents."""
    year = period.this_year
    units = person.spm_unit.reference_entity.members_entity_id
    age = person("age", year)
    head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    first, second = co_resident_parent_indices(person, year)
    filing_apart = _filing_apart(person, year, head_or_spouse, first, second)
    idle = ~has_need_reason
    # A resident parent's spouse also needs a reason, even on a separate return.
    idle_couple = (
        _or_entered_spouse(person, year, idle)
        | person.marital_unit.any(idle)
        | (head_or_spouse & person.tax_unit.any(head_or_spouse & idle))
        | (filing_apart & person.spm_unit.any(filing_apart & idle))
    )

    id_1 = person("parent_1_id", year)
    id_2 = person("parent_2_id", year)
    known = (id_1 != 0) & (id_2 != 0) & (id_1 != id_2)
    eligible = person("mi_ccap_child_in_care", period) & known
    has_parent = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        at_home = index >= 0
        adult = at_home & (units[index] == units) & (age[index] >= 18)
        has_parent |= adult
        eligible = eligible & (~at_home | (adult & ~idle_couple[index]))
    # An idle guardian in the group ends the aid, unless the guardian has a
    # child of their own in the household.
    guardian = (
        head_or_spouse
        & idle
        & _entered_in_group(person, period)
        & (linked_child_count(person, year, age < 18) == 0)
        & (person("own_children_in_household", year) == 0)
    )
    return eligible & has_parent & ~person.spm_unit.any(guardian)
