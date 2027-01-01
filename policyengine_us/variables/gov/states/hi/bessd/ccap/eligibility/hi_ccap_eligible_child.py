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


def may_be_in_first_to_work(spm_unit, period):
    """Taking part in First-to-Work counts too (section 17-798.3-9(b)(3)(E)). It
    is for recipients of TANF (section 17-798.3-2), and no entry says who takes
    part. So a home that gets Hawaii TANF this month isn't tested.
    """
    income = spm_unit("hi_ccap_tanf_income", period) > 0
    own_income = has_entry(spm_unit, "hi_ccap_tanf_income", period, "spm_units")
    own_tanf = has_entry(spm_unit, "hi_tanf", period, "spm_units")
    if not np.any(own_income | own_tanf):
        return income
    # Another home's entry of either amount leaves zero here. A home without
    # an entry of its own then goes by take-up and eligibility.
    receives = where(
        own_tanf,
        spm_unit("hi_tanf", period) > 0,
        spm_unit("hi_tanf_eligible", period),
    )
    takes_up = spm_unit("takes_up_tanf_if_eligible", period.this_year)
    return where(own_income, income, takes_up & receives)


def minor_parent_left_school(person, period, parameters):
    """From September 2021, exclude a child whose named parents at home are
    all under 18 if one is reported out of school with no entry showing study,
    training, work, protective services or a disability and the home receives
    no Hawaii TANF that month (HAR 17-798.3-9(b)(3)(I)). A child under a
    court-ordered care plan stays (section 17-798.3-9(b)(3)(F)).
    """
    year = period.this_year
    limit = parameters(period).gov.states.hi.bessd.ccap.age.minor_age_limit
    minor = person("age", year) < limit
    left_school = has_entry(person, "is_in_k12_school", period) & ~person(
        "is_in_k12_school", year
    )
    studies = (
        person("is_full_time_student", year)
        | person("is_full_time_college_student", year)
        | person("four_year_college_student", year)
        | person("is_in_secondary_school", year)
        | person("is_part_time_college_student", year)
        | person("technical_institution_student", year)
        | person("hi_ccap_is_at_least_half_time_student", period)
        # HAR 17-798.3-9(b)(3)(D) counts education and job, vocational
        # or employment training without a minimum number of hours.
        | person("hi_tanf_part_time_secondary_student", year)
        | person(
            "attends_eligible_educational_institution_for_lifetime_learning_credit",
            year,
        )
        | (
            person(
                "medicaid_community_engagement_less_than_half_time_education_hours",
                year,
            )
            > 0
        )
        | person("is_snap_employment_training_student", year)
        | person("is_snap_work_incentive_student", year)
        | person("is_snap_employment_training_or_work_incentive_student", year)
        | person("is_snap_higher_ed_student", year)
        | person("is_federal_work_study_participant", year)
        | person(
            "attends_eligible_educational_institution_for_american_opportunity_credit",
            year,
        )
        | person("is_enrolled_at_least_half_time_for_american_opportunity_credit", year)
        | (person("qualified_tuition_expenses", year) > 0)
        | (person("weekly_snap_work_program_hours", year) > 0)
        | (person("medicaid_community_engagement_work_program_hours", year) > 0)
        # A work program can be training under (D) or First-to-Work under (E).
        | person("is_in_work_program", period)
        | person("is_snap_work_program_participant", period)
        | (person("pell_grant_months_in_school", year) > 0)
        | (person("cost_of_attending_college", year) > 0)
        | person("is_pursuing_credential_for_american_opportunity_credit", year)
        | person("is_in_k12_nonpublic_school", year)
    )
    # Read the entered variables too. Another home's entry of a calculated
    # one leaves zero there for everybody else in the calculation.
    works = (
        (person("weekly_hours_worked_before_lsr", year) > 0)
        | (person("monthly_hours_worked", year) > 0)
        | (person("hours_worked_last_week", year) > 0)
        | (person("employment_income", year) > 0)
        | (person("employment_income_before_lsr", year) > 0)
        | (person("self_employment_income", year) > 0)
        | (person("self_employment_income_before_lsr", year) > 0)
        | (person("sstb_self_employment_income", year) > 0)
        | (person("sstb_self_employment_income_before_lsr", year) > 0)
        | (person("farm_operations_income", year) > 0)
        | (person("farm_income", year) > 0)
        # Work paid in kind may have no reported wages or usual hours.
        | (person("weeks_worked", year) > 0)
        | (person("snap_work_requirement_weekly_hours", year) > 0)
    )
    services = person("receives_or_needs_protective_services", year)
    excused = services | person("is_disabled", year)
    homes = person.spm_unit.reference_entity
    unit = homes.members_entity_id
    first_to_work = may_be_in_first_to_work(homes, period)[unit]
    idle = minor & left_school & ~studies & ~works & ~excused & ~first_to_work
    has_idle_parent = np.zeros(person.count, dtype=bool)
    has_adult_parent = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        in_unit = (parent >= 0) & (unit[parent] == unit)
        has_idle_parent |= in_unit & idle[parent]
        has_adult_parent |= in_unit & ~minor[parent]
    # Go by the plan's own entries where a child has no answer of its own.
    has_plan = where(
        has_entry(person, "hi_ccap_court_ordered_protective_care", period),
        person("hi_ccap_court_ordered_protective_care", period),
        services & person.spm_unit("hi_ccap_has_court_ordered_child_care_plan", period),
    )
    return has_idle_parent & ~has_adult_parent & ~has_plan


class hi_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for Hawaii CCAP"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=9",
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
