from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


class medicaid_work_requirement_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Medicaid via work requirement"
    definition_period = YEAR
    reference = (
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib12082025.pdf",
        "https://www.law.cornell.edu/uscode/text/42/1382c#a_3",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=242",
        "https://www.ecfr.gov/current/title-42/section-435.554#p-435.554(c)(4)",
        "https://www.govinfo.gov/content/pkg/FR-2026-06-03/pdf/2026-11094.pdf#page=25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        # Works or participates in qualifying activities no less than 80 hours.
        activity_hours = person("medicaid_community_engagement_activity_hours", period)
        meets_monthly_activity_hours = activity_hours >= p.monthly_hours_threshold
        # Monthly income of at least federal minimum wage times 80 hours.
        monthly_income_threshold = (
            parameters(period).gov.dol.minimum_wage * p.monthly_hours_threshold
        )
        meets_monthly_income = person("medicaid_household_income", period) >= (
            monthly_income_threshold * MONTHS_IN_YEAR
        )
        seasonal_worker = person(
            "is_medicaid_community_engagement_seasonal_worker", period
        )
        six_month_average_income = person(
            "medicaid_community_engagement_six_month_average_income", period
        )
        meets_seasonal_worker_income = seasonal_worker & (
            six_month_average_income >= monthly_income_threshold
        )
        # The individual is enrolled in an educational program at least half-time.
        is_enrolled_at_least_half_time = person(
            "is_full_time_student", period
        ) | person("is_part_time_college_student", period)
        pass_through_eligible = person(
            "medicaid_community_engagement_pass_through_eligible",
            period.first_month,
        )
        # Pregnant or postpartum medical assistance.
        is_pregnant_or_postpartum = person("is_pregnant_for_medicaid_nfc", period)
        # Has attained age of 19 and is under 65 is require to work p.693 (bb)
        age = person("age", period)
        work_required_age = p.age_range.calc(age)
        # Former foster care Medicaid eligibility group.
        was_in_foster_care = person("was_in_foster_care", period)
        former_foster_care_youth = was_in_foster_care & (
            age < p.former_foster_care_age_limit
        )
        # American Indian or Alaska Native / IHS eligibility exclusion.
        is_aian_exempt = person(
            "is_american_indian_or_alaska_native_for_medicaid_ce", period
        )
        has_ihs_coverage = person(
            "has_indian_health_service_coverage_at_interview", period
        )
        # Entitled to or enrolled in Medicare Part A or B.
        medicare_eligible = person("is_medicare_eligible", period)
        is_dependent = person("is_tax_unit_dependent", period)
        is_disabled = person("is_disabled", period)
        # SSA 1902(xx)(9)(A)(ii)(IV): a veteran with a disability rated as
        # total under 38 U.S.C. 1155, which 42 CFR 435.554(c)(4) reads as "a
        # temporary or permanent disability ... rated as 100 percent (total)".
        # CMS treats a total rating based on individual unemployability the
        # same way (91 FR 33372, preamble).
        eligible_veteran = person("is_fully_disabled_service_connected_veteran", period)
        # blind or disabled or is_incapable_of_self_care p.694 (V)
        is_blind = person("is_blind", period)
        is_incapable_of_self_care = person("is_incapable_of_self_care", period)
        # "Blind or disabled" is defined by cross-reference to section 1614
        # of the Social Security Act, so the SSI disability test also exempts.
        is_ssi_disabled = person("is_ssi_disabled", period)
        # NOTE: is_permanently_and_totally_disabled (IRC 22(e)(3)) is not read
        # here. Enter a section 1614 disability as is_ssi_disabled or
        # is_disabled.
        eligible_disabled = (
            is_blind | is_disabled | is_ssi_disabled | is_incapable_of_self_care
        )
        medically_frail = person(
            "is_medically_frail_or_has_special_medical_needs_for_medicaid_ce",
            period,
        )
        treatment_program_participant = person(
            "is_in_medicaid_community_engagement_treatment_program", period
        )
        # Current and recent incarceration exclusions/exceptions.
        is_incarcerated = person("is_incarcerated", period)
        was_recently_incarcerated = person(
            "was_recently_incarcerated_for_medicaid_ce", period
        )
        # Optional short-term hardship exceptions (42 CFR 435.555(d)(1) and
        # (d)(4)), elected by the state and requested by the person:
        # hospitalization / services of similar acuity, and travel outside the
        # community for medical care. The disaster-declaration and
        # county-unemployment hardships require external data and are not
        # modeled here (#8270).
        is_hospitalized = person("is_hospitalized_for_medicaid_ce", period)
        has_long_distance_medical_travel = person(
            "has_long_distance_medical_travel_for_medicaid_ce", period
        )
        # SSA 1902(xx)(9)(A)(ii)(III). Presume the filer and spouse care
        # for qualifying dependents. A claimed adult needs a link to the
        # child or evidence of parenthood for a child without parent IDs.
        needs_care = is_dependent & ((age <= p.dependent_age_limit) | is_disabled)
        linked_parent = linked_child_count(person, period, needs_care) > 0
        unlinked_child = needs_care & ~has_parent_ids(person, period)
        caregiver = person.tax_unit.any(needs_care) & (
            ~is_dependent
            | linked_parent
            | (possible_parent(person, period) & person.tax_unit.any(unlinked_child))
        )
        exempted_from_work = (
            is_enrolled_at_least_half_time
            | pass_through_eligible
            | is_pregnant_or_postpartum
            | former_foster_care_youth
            | is_aian_exempt
            | has_ihs_coverage
            | medicare_eligible
            | caregiver
            | eligible_veteran
            | eligible_disabled
            | medically_frail
            | treatment_program_participant
            | is_incarcerated
            | was_recently_incarcerated
            | is_hospitalized
            | has_long_distance_medical_travel
        )
        meets_base_requirement = (
            meets_monthly_activity_hours
            | meets_monthly_income
            | meets_seasonal_worker_income
            | exempted_from_work
        )
        return where(work_required_age, meets_base_requirement, True)
