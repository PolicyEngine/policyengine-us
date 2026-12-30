from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_is_dependent_parent import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.eligibility.hi_ccap_is_family_unit_member import (
    family_entered,
    family_members,
    names_parent_in_unit,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.eligibility.il_ccap_parent_meets_working_requirements import (
    is_pupil,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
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
        dependents = dependent_caretakers(spm_unit, period.this_year, parameters)
        p = parameters(period).gov.states.hi.bessd.ccap.age
        age = spm_unit.members("age", period.this_year)
        child = age < p.protective_child_limit
        minor_parent = dependents & (age < p.minor_age_limit)
        return activity_eligible(
            spm_unit, period, caretakers, dependents, child, minor_parent
        )


def activity_caretakers(spm_unit, year, parameters):
    # HAR 17-798.3-9(b)(3) and -15(1) test the same caretakers.
    person = spm_unit.members
    in_unit = person.spm_unit.any
    p = parameters(year).gov.states.hi.bessd.ccap.age
    age = person("age", year)
    child = age < p.protective_child_limit
    filers = person("is_tax_unit_head_or_spouse", year)
    family = family_members(person, year, parameters)
    entered = family_entered(person, year)
    adult = family & ~child
    # Keep the original filers if no family member is a head or spouse. If the
    # home entered such a family for a child, its adults are the caretakers.
    others = where(entered & in_unit(child) & in_unit(adult), adult, filers)
    caretakers = filers & family
    caretakers = where(in_unit(caretakers), caretakers, others)
    # While a child in care has an empty parent entry, a filer outside the
    # family may be the second parent. In the Census supplements of 2023 to
    # 2026, an idle filer less than 15 years from a working parent's age is
    # the second parent in 924 homes and somebody else in 451. Keep testing
    # that filer, unless the home entered its family.
    in_care = child & (person("childcare_hours_per_week", year) > 0)
    in_care = where(in_unit(in_care), in_care, child)
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    unsettled = (spm_unit.sum(adult) == 1) & spm_unit.any(in_care & open_slot)
    adult_age = spm_unit.project(spm_unit.max(where(adult, age, 0)))
    similar_age = abs(age - adult_age) < PARENT_AGE_GAP
    possible_parent = (
        filers
        & ~entered
        & similar_age
        & ~names_parent_in_unit(person, year, caretakers)
    )
    return caretakers | (possible_parent & spm_unit.project(unsettled))


def dependent_caretakers(spm_unit, year, parameters):
    person = spm_unit.members
    return person("hi_ccap_is_dependent_parent", year) & family_members(
        person, year, parameters
    )


def enrolled(person, period, minor_parent):
    """Full-time students, and minor parents in any school or college.

    HAR 17-798.3-9(b)(3)(D) asks only for enrollment. Another home's entry of
    full-time study or school leaves both false for a pupil without one, so
    is_pupil restores the assumption that a minor goes to school.
    """
    year = period.this_year
    in_school = (
        is_pupil(person, year)
        | person("is_full_time_college_student", year)
        | person("is_part_time_college_student", year)
        | person("hi_ccap_is_at_least_half_time_student", period)
    )
    return person("is_full_time_student", year) | (minor_parent & in_school)


def activity_eligible(
    spm_unit, period, is_caretaker, dependents=None, child=None, minor_parent=False
):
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
    is_student = enrolled(person, period, minor_parent)
    protective_services = person(
        "receives_or_needs_protective_services", period.this_year
    )
    real_activity = is_employed | is_student | protective_services
    # Disability is NOT a standalone activity: under HAR 17-798.2-9(b)(2)(H)
    # and (I), an incapacitated caretaker qualifies the family only via an
    # activity link -- when the other caretaker is in an approved
    # activity. A single idle disabled caretaker, or two idle disabled
    # parents, do not qualify.
    is_disabled = person("is_disabled", period.this_year)
    # A caretaker who is neither in a real activity nor disabled disqualifies
    # the unit outright.
    tested = is_caretaker if dependents is None else is_caretaker | dependents
    inactive = tested & ~real_activity
    active = is_caretaker & real_activity
    available = person.spm_unit.sum(active)
    if dependents is not None:
        # HAR 17-798.3-9(b)(3). For each disabled caretaker, exclude
        # their own parents from the possible active second parents.
        year = period.this_year
        unit = spm_unit.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        in_care = child & (person("childcare_hours_per_week", year) > 0)
        # HAR 17-798.3-9(b)(3)(I) requires a minor parent's own participation in
        # (A) through (G). The adult applicant's activity cannot stand in for it.
        # If only the count of own children shows a minor's child, every child
        # in care with an empty parent entry is theirs. Then (G) needs another
        # parent of such a child.
        by_count = minor_parent & (linked_child_count(person, year, in_care) == 0)
        open_slot = (person("parent_1_id", year) == 0) | (
            person("parent_2_id", year) == 0
        )
        other_parent = real_activity & is_parent_of_child_in_spm_unit(
            person, year, in_care & open_slot
        )
        available = where(
            minor_parent, by_count * person.spm_unit.sum(other_parent), available
        )
        for parent in (first, second):
            own_parent = where(minor_parent, other_parent[parent], active[parent])
            available = available - (
                (parent >= 0) & (unit[parent] == unit) & own_parent
            )
        available = available > 0
        # Section 9(b)(3)(G). A dependent can supply the activity only
        # for the other parent named by the same child in care. A disabled
        # minor parent needs that other parent, dependent or not.
        pair = (
            in_care
            & (first >= 0)
            & (second >= 0)
            & (unit[first] == unit)
            & (unit[second] == unit)
        )
        supporting = tested & real_activity
        for parent, other in ((first, second), (second, first)):
            qualifies = (
                pair
                & supporting[other]
                & (first[parent] != other)
                & (second[parent] != other)
            )
            available[parent[qualifies]] = True
    return ~spm_unit.any(inactive & (~is_disabled | (available == 0)))
