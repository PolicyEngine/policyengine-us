from policyengine_us.model_api import *


def medicare_status_allowed(person, period, status, allowed_statuses):
    # The Rhode Island LTSS monthly Medicare screen uses this same test.
    listed = np.isin(status.decode_to_str(), allowed_statuses)
    applicant = status == status.possible_values.ASYLUM_APPLICANT
    return listed & (
        ~applicant | person("has_medicaid_lawfully_residing_immigration_status", period)
    )


def medicare_before_age(person, period, parameters):
    """Check the independent routes before the age-based start month."""
    p = parameters(period).gov.hhs.medicare.eligibility
    gets_ssdi = person("social_security_disability", period) > 0
    months = person("months_receiving_social_security_disability", period)
    # 42 U.S.C. 426(h) waives the 24-month waiting period for a person with
    # ALS who is entitled to disability benefits.
    is_disability_eligible = gets_ssdi & (
        (months >= p.min_months_receiving_social_security_disability)
        | person("has_als", period)
    )
    # 42 U.S.C. 426-1: end-stage renal disease is a route of its own.
    is_esrd_eligible = person("meets_medicare_esrd_entitlement", period)
    return is_disability_eligible | is_esrd_eligible


class is_medicare_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for Medicare"
    definition_period = YEAR
    documentation = (
        "Annual eligibility means eligible in at least one month. Monthly "
        "Medicaid exclusions apply the independent Medicare routes before "
        "age entitlement begins. Under 42 CFR 406.10(b)(1), "
        "age-based Part A entitlement starts in the month the person attains "
        "65 if otherwise qualified.\n"
        "CMS, Original Medicare (Part A and B) Eligibility and Enrollment\n"
        "https://www.cms.gov/medicare/enrollment-renewal/health-plans/original-part-a-b\n"
        "Above link includes the following text:\n"
        "  Part A coverage begins the month the individual turns age 65\n"
        "Four routes are modeled: age 65; 24 months of Social Security "
        "disability benefits (42 U.S.C. 426(b)); Social Security disability "
        "benefits for a person with ALS, without the 24-month wait (426(h)); "
        "and end-stage renal disease (426-1), through the "
        "meets_medicare_esrd_entitlement input. Everyone is treated as "
        "grandfathered under "
        "42 U.S.C. 1395mmm(b)(1) through 2026, as the model has no input for "
        "enrollment on July 4, 2025."
    )
    reference = (
        "https://www.cms.gov/medicare/enrollment-renewal/health-plans/original-part-a-b",
        "https://www.law.cornell.edu/uscode/text/42/1395o#a",
        "https://www.law.cornell.edu/uscode/text/42/426#h",
        "https://www.law.cornell.edu/uscode/text/42/426-1",
        "https://www.law.cornell.edu/uscode/text/8/1611#b_3",
        "https://www.ecfr.gov/current/title-8/section-1.3",
        "https://www.law.cornell.edu/uscode/text/42/1395mmm",
        # PDF pages 249-250
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=249",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicare.eligibility
        is_age_eligible = person("age", period) >= p.min_age
        status = person("immigration_status", period)
        statuses = status.possible_values
        # 42 U.S.C. 1395mmm(a) limits Medicare to the statuses listed from 2027, with
        # everyone treated as grandfathered under 1395mmm(b)(1) until then. The earlier
        # list follows 8 U.S.C. 1611(b)(3), which requires lawful presence.
        allowed = medicare_status_allowed(
            person, period, status, p.immigration_statuses
        )
        # 42 U.S.C. 1395o(a)(2): at 65, a person without Part A may enroll in
        # Part B only as a citizen or a permanent resident of five years.
        is_long_term_resident = (status == statuses.LEGAL_PERMANENT_RESIDENT) & (
            person("years_since_us_entry", period) >= p.permanent_resident_years
        )
        # 42 U.S.C. 1395o(a)(1): entitlement to Part A opens Part B to anyone else
        # with an allowed status. Quarters stand in for entitlement on the person's
        # own or a spouse's record (42 U.S.C. 426(a)). The limit in 8 U.S.C. 1611(b)(3)
        # to wages from authorized employment isn't modeled.
        has_part_a_work_history = (
            person("medicare_quarters_of_coverage", period)
            >= parameters(
                period
            ).gov.hhs.medicare.part_a.premium_free_quarters_threshold
        )
        can_enroll_at_age = (
            (status == statuses.CITIZEN)
            | is_long_term_resident
            | (allowed & has_part_a_work_history)
        )
        return (is_age_eligible & can_enroll_at_age) | (
            medicare_before_age(person, period, parameters) & allowed
        )
