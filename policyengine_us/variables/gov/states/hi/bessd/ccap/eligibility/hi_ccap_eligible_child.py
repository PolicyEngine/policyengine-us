from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def meets_age_and_status(person, period, parameters):
    p = parameters(period).gov.states.hi.bessd.ccap.age
    age = person("age", period.this_year)
    # Under 13 (HAR 17-798.2-9(a)(1)).
    under_age_limit = age < p.child_limit
    # 13 through 17 with a physical or mental incapacity preventing
    # self-care (HAR 17-798.2-9(a)(2)). The disabled-child threshold is
    # inclusive (up through 17), so use <=.
    is_disabled = person("is_disabled", period.this_year)
    disabled_eligible = (
        is_disabled & (age >= p.child_limit) & (age <= p.disabled_child_limit)
    )
    protective_care = person("hi_ccap_court_ordered_protective_care", period)
    age_eligible = under_age_limit | disabled_eligible | protective_care
    immigration_eligible = person(
        "is_ccdf_immigration_eligible_child", period.this_year
    )
    return age_eligible & immigration_eligible


def minor_parent_left_school(person, period, parameters):
    """Children whose own parent is a minor at home without any activity.

    HAR 17-798.3-9(b)(3)(I). The entries have to show it: the child's parent id
    names the minor, and the minor's own entry says that they aren't in school.
    is_full_time_student entered as false can also mean part-time school.
    """
    year = period.this_year
    limit = parameters(period).gov.states.hi.bessd.ccap.age.minor_age_limit
    minor = person("age", year) < limit
    left_school = has_entry(person, "is_in_k12_school", period) & ~person(
        "is_in_k12_school", year
    )
    studies = (
        person("is_full_time_student", year)
        | person("is_in_secondary_school", year)
        | person("is_part_time_college_student", year)
        | person("technical_institution_student", year)
        | person("hi_ccap_is_at_least_half_time_student", period)
    )
    works = (
        (person("weekly_hours_worked_before_lsr", year) > 0)
        | (person("employment_income", year) > 0)
        | (person("self_employment_income", year) > 0)
        | (person("sstb_self_employment_income", year) > 0)
    )
    excused = person("receives_or_needs_protective_services", year) | person(
        "is_disabled", year
    )
    idle = minor & left_school & ~studies & ~works & ~excused
    unit = person.spm_unit.reference_entity.members_entity_id
    has_idle_parent = np.zeros(person.count, dtype=bool)
    has_adult_parent = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        in_unit = (parent >= 0) & (unit[parent] == unit)
        has_idle_parent |= in_unit & idle[parent]
        has_adult_parent |= in_unit & ~minor[parent]
    return has_idle_parent & ~has_adult_parent


class hi_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for Hawaii CCAP"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19",
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=21",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=14",
    )

    def formula(person, period, parameters):
        return meets_age_and_status(person, period, parameters)

    def formula_2021_08_06(person, period, parameters):
        return meets_age_and_status(
            person, period, parameters
        ) & ~minor_parent_left_school(person, period, parameters)
