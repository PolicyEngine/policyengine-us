import numpy as np
from policyengine_us.model_api import where
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.eligibility.mi_ccap_child_income_waived import (
    _filing_apart,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _may_have_need_reason(person, period):
    """Whether entries leave open that a parent has a need reason."""
    year = period.this_year
    # Study or training, a disability and treatment (BEM 703 pp. 6-12). Another
    # family's direct entry of social_security_disability stores zero here, so
    # the reported amount counts too.
    signs = [
        person(name, year) > 0
        for name in (
            "is_full_time_college_student",
            "is_part_time_college_student",
            "is_in_secondary_school",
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


def _names_idle_parent(in_care, units, first, second, asked, idle):
    """Children in care who name an idle parent beside a parent who is asked."""
    found = np.zeros(len(in_care), dtype=bool)
    for own, other in ((first, second), (second, first)):
        pair = in_care & (own >= 0) & (other >= 0)
        pair = pair & (units[own] == units) & (units[other] == units)
        found |= pair & idle[own] & asked[other]
    return found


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
    # One household head and one household spouse in the unit are a couple.
    unit = person.spm_unit
    head = person("is_household_head", year)
    partner = person("is_household_spouse", year)
    couple = (head | partner) & (unit.sum(head) == 1) & (unit.sum(partner) == 1)
    belongs = (
        named
        | person.marital_unit.any(named)
        | (head_or_spouse & person.tax_unit.any(named & head_or_spouse))
        | (filing_apart & unit.any(filing_apart & named))
        | (couple & unit.any(couple & named))
    )
    outside = person("mi_ccap_is_outside_program_group", period)
    leaves = outside | (spm_unit.project(settled) & ~belongs)
    # Keep the original test if no head or spouse would remain.
    remains = spm_unit.any(head_or_spouse & ~leaves)
    asked = head_or_spouse & where(spm_unit.project(remains), ~leaves, True)
    # A parent claimed as a dependent needs a reason too. The unit loses its aid
    # only if every child in care names such a parent. An enrolled family keeps
    # it until the certification ends (BEM 703 p. 1).
    idle = ~asked & ~has_need_reason & ~_may_have_need_reason(person, period)
    idle &= person("age", year) >= 18
    names_idle = _names_idle_parent(in_care, units, first, second, asked, idle)
    spared = spm_unit.any(in_care & ~names_idle) | spm_unit("mi_ccap_enrolled", period)
    return (asked & ~has_need_reason) | (names_idle & ~spm_unit.project(spared))
