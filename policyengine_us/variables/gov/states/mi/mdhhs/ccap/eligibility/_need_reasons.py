import numpy as np
from policyengine_us.model_api import where
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.eligibility.mi_ccap_child_income_waived import (
    _filing_apart,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _second_parents(person, year, in_care, units, first, second, asked):
    """Adults whom a child in care names beside a parent who is asked."""
    found = np.zeros(person.count, dtype=bool)
    for own, other in ((first, second), (second, first)):
        pair = in_care & (own >= 0) & (other >= 0)
        pair = pair & (units[own] == units) & (units[other] == units)
        pair = pair & asked[other]
        found[own[pair]] = True
    # These entries leave open whether the parent has a need reason: study
    # without full-time status, pay without hours, and a disability.
    studies = (
        person("is_full_time_college_student", year)
        | person("is_part_time_college_student", year)
        | person("is_in_secondary_school", year)
    )
    has_pay = (
        (person("employment_income_before_lsr", year) > 0)
        | (person("self_employment_income_before_lsr", year) != 0)
        | (person("sstb_self_employment_income_before_lsr", year) != 0)
    )
    no_hours = person("weekly_hours_worked_before_lsr", year) == 0
    disabled = (
        person("is_disabled", year)
        | person("is_permanently_and_totally_disabled", year)
        | (person("social_security_disability", year) > 0)
    )
    unsettled = studies | (has_pay & no_hours) | disabled
    adult = person("age", year) >= 18
    return found & ~asked & adult & ~unsettled


def lacks_need_reason_by_child(spm_unit, period, head_or_spouse, has_need_reason):
    """People who must have a need reason and have none (BEM 703 p. 4)."""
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
        named
        | person.marital_unit.any(named)
        | (head_or_spouse & person.tax_unit.any(named & head_or_spouse))
        | (filing_apart & person.spm_unit.any(filing_apart & named))
    )
    outside = person("mi_ccap_is_outside_program_group", period)
    leaves = outside | (spm_unit.project(settled) & ~belongs)
    # Keep the original test if no head or spouse would remain.
    remains = spm_unit.any(head_or_spouse & ~leaves)
    asked = head_or_spouse & where(spm_unit.project(remains), ~leaves, True)
    return (
        asked | _second_parents(person, year, in_care, units, first, second, asked)
    ) & ~has_need_reason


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
        person.marital_unit.any(idle)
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
    return eligible & has_parent
