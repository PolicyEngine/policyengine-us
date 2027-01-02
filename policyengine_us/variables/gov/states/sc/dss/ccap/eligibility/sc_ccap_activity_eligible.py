from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


def dependent_parents(spm_unit, period):
    person = spm_unit.members
    year = period.this_year
    outside = person("sc_ccap_is_outside_family", year)
    # Either ID identifies an adult parent. An un-emancipated minor's own
    # parent is the applicant (manual sections 2.1.2 and 2.1.8). Do not infer
    # parents from other dependent members when the child supplies no IDs.
    linked = (
        has_parent_ids(person, year)
        & person("sc_ccap_in_care", period)
        & person("sc_ccap_eligible_child", period)
        & ~outside
    )
    named = is_parent_of_child_in_spm_unit(person, year, linked)
    return (
        named
        & person("is_adult", year)
        & ~outside
        & person("is_tax_unit_dependent", year)
    )


class sc_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Carolina CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=22"
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.eligibility
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        if period.start.year >= 2025:
            outside = person("sc_ccap_is_outside_family", period.this_year)
            is_head_or_spouse = is_head_or_spouse & ~outside
            # A parent of 18 or older can be a dependent of a grandparent who is
            # outside the family. If no head or spouse is left, the adults in
            # the family take the test.
            nobody_left = spm_unit.any(outside) & ~spm_unit.any(is_head_or_spouse)
            family_adult = person("is_adult", period.this_year) & ~outside
            is_head_or_spouse = where(
                spm_unit.project(nobody_left),
                family_adult,
                is_head_or_spouse,
            )
        tested_parents = np.zeros(person.count, dtype=bool)
        if period.start.year >= 2023:
            tested_parents = dependent_parents(spm_unit, period)
            is_head_or_spouse = is_head_or_spouse | tested_parents
        hours_worked = person("weekly_hours_worked", period.this_year)
        meets_work_requirement = hours_worked >= p.activity_hours
        is_student = person("is_full_time_student", period.this_year)
        blank = tested_parents & ~reported(
            person, "is_full_time_student", period.this_year
        )
        is_student = is_student | (
            blank
            & (
                person("is_full_time_college_student", period.this_year)
                | person("is_in_secondary_school", period.this_year)
            )
        )
        # Per Section 2.13, a disabled parent satisfies the activity
        # requirement (one parent working/school + other disabled,
        # or both parents disabled).
        is_disabled = person("is_disabled", period.this_year)
        individually_eligible = meets_work_requirement | is_student | is_disabled
        # Require at least one tested adult and check each one individually.
        has_head_or_spouse = spm_unit.sum(is_head_or_spouse) >= 1
        all_covered = spm_unit.sum(is_head_or_spouse & ~individually_eligible) == 0
        return has_head_or_spouse & all_covered
