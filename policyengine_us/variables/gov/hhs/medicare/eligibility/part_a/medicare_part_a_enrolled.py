from policyengine_us.model_api import *


class medicare_part_a_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in Medicare Part A"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/426",
        "https://www.law.cornell.edu/cfr/text/42/406.6",
        "https://www.law.cornell.edu/cfr/text/42/406.10",
        "https://www.law.cornell.edu/uscode/text/42/1395i-2#a",
        "https://www.law.cornell.edu/cfr/text/42/406.20",
        "https://www.cms.gov/medicare/enrollment-renewal/health-plans/original-part-a-b",
    )
    documentation = (
        "Part A coverage in the month. A senior receiving recurring Social Security or "
        "railroad benefits with premium-free Part A is covered automatically, "
        "as are SSDI recipients who meet the annual disability screen. "
        "In the year a person turns 65, automatic coverage starts in "
        "social_security_birth_month, or a month earlier when "
        "social_security_birth_day is 1. Without a birth month it covers the "
        "whole year. "
        "Anyone else is covered once enrolled in Medicare, except that a senior buying Part A "
        "must also have Part B. Set false for a Part B-only enrollee."
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.medicare.eligibility
        age = person("age", year)
        age_eligible = age >= p.min_age
        premium_free = person("is_premium_free_part_a", year)
        # 42 CFR 406.6(b)(2)-(3) requires recurring benefits.
        retirement = (person("social_security", year) > 0) | (
            person("railroad_benefits_excluding_lump_sums", year) > 0
        )
        # 42 CFR 406.10(b)(1): entitlement begins with the first month at 65. CMS
        # starts it a month earlier for a birthday on the first of the month. An
        # unentered birth month is 0, so no month precedes it.
        born_on_first = person("social_security_birth_day", year) == 1
        first_month = person("social_security_birth_month", year) - born_on_first
        turns_65_later = (age < p.min_age + 1) & (period.start.month < first_month)
        automatic = age_eligible & premium_free & retirement & ~turns_65_later
        disability = person("is_medicare_eligible", year) & person(
            "meets_medicare_disability_entitlement", year
        )
        needs_part_b = age_eligible & ~premium_free
        enrolled = person("medicare_enrolled", year) & (
            ~needs_part_b | person("medicare_part_b_enrolled", year)
        )
        return automatic | disability | enrolled
