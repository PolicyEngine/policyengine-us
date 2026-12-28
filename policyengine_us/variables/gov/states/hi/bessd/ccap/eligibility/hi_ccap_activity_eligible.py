from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_is_dependent_parent import (
    PARENT_AGE_GAP,
)


class hi_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Hawaii CCAP based on caretaker activity"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=15",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=20",
    )

    def formula(spm_unit, period, parameters):
        filers = spm_unit.members("is_tax_unit_head_or_spouse", period.this_year)
        return activity_eligible(spm_unit, period, filers)

    def formula_2021_08_06(spm_unit, period, parameters):
        caretakers = activity_caretakers(spm_unit, period.this_year, parameters)
        dependents = dependent_caretakers(spm_unit, period.this_year)
        return activity_eligible(spm_unit, period, caretakers, dependents)


def activity_caretakers(spm_unit, year, parameters):
    # HAR 17-798.3-9(b)(3) and -15(1) test the same caretakers. Keep
    # the original filers if no family member is a head or spouse.
    person = spm_unit.members
    filers = person("is_tax_unit_head_or_spouse", year)
    family = person("hi_ccap_is_family_unit_member", year)
    caretakers = filers & family
    caretakers = where(spm_unit.project(spm_unit.any(caretakers)), caretakers, filers)
    # While a child has an empty parent entry, a filer outside the family may
    # be the second parent. In the Census supplements of 2023 to 2026, an idle
    # filer less than 15 years from a working parent's age is the second
    # parent in 924 homes and somebody else in 451. Keep testing that filer.
    p = parameters(year).gov.states.hi.bessd.ccap.age
    age = person("age", year)
    child = age < p.protective_child_limit
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    adult = family & ~child
    unsettled = (spm_unit.sum(adult) == 1) & spm_unit.any(child & open_slot)
    adult_age = spm_unit.project(spm_unit.max(where(adult, age, 0)))
    similar_age = abs(age - adult_age) < PARENT_AGE_GAP
    return caretakers | (filers & spm_unit.project(unsettled) & similar_age)


def dependent_caretakers(spm_unit, year):
    person = spm_unit.members
    return person("hi_ccap_is_dependent_parent", year) & person(
        "hi_ccap_is_family_unit_member", year
    )


def activity_eligible(spm_unit, period, is_caretaker, dependents=False):
    person = spm_unit.members
    # Approved activities (HAR 17-798.2-9(b)(2)). We model the core work,
    # education/training, and protective-services pathways. Activity
    # pathways for short-term job offers, employment breaks, job search,
    # first-to-work, and protective-order day care rely on timing windows
    # we don't track at the moment. Use the pre-labor-supply-response work
    # hours to avoid a circular dependency with behavioral responses.
    is_employed = (person("weekly_hours_worked_before_lsr", period.this_year) > 0) | (
        person("employment_income", period.this_year) > 0
    )
    is_student = person("is_full_time_student", period.this_year)
    protective_services = person(
        "receives_or_needs_protective_services", period.this_year
    )
    real_activity = is_employed | is_student | protective_services
    # Disability is NOT a standalone activity: under HAR 17-798.2-9(b)(2)(H)
    # and (I), an incapacitated caretaker qualifies the family only via an
    # activity link -- when the OTHER head/spouse is in an approved
    # activity. A single idle disabled caretaker, or two idle disabled
    # parents, do not qualify.
    is_disabled = person("is_disabled", period.this_year)
    # A caretaker who is neither in a real activity nor disabled disqualifies
    # the unit outright.
    n_inactive_nondisabled = spm_unit.sum(
        (is_caretaker | dependents) & ~real_activity & ~is_disabled
    )
    # A dependent cannot establish a two-parent family under (G).
    # A disabled, non-active filer is covered only if another filer
    # is in a real activity.
    n_disabled_inactive = spm_unit.sum(is_caretaker & ~real_activity & is_disabled)
    n_real_active = spm_unit.sum(is_caretaker & real_activity)
    return (n_inactive_nondisabled == 0) & (
        (n_disabled_inactive == 0) | (n_real_active >= 1)
    )
