from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
    # shows no second parent. Nobody under 18 is newly asked.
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
    return (
        studies
        | (has_pay & (hours_worked == 0))
        | person("is_permanently_and_totally_disabled", year)
        | person.spm_unit("is_tanf_enrolled", period)
    )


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
        any_released = spm_unit.project(spm_unit.any(released))
        asked = (
            (filer & ~released)
            | (named & any_released)
            | (second_parent & ~_may_be_active(person, period, hours_worked))
        )
        # Section 4.6.4(A)(1)(a): one parent of two, or an only parent.
        other_adult = (person("age", year) >= 18) & ~asked & ~released
        only_parent = (spm_unit.sum(asked) == 1) & ~spm_unit.any(other_adult)
        one_active = spm_unit.any(asked & active)
        excused = person("is_disabled", year) & spm_unit.project(
            only_parent | one_active
        )
        return ~spm_unit.any(asked & ~active & ~excused)
