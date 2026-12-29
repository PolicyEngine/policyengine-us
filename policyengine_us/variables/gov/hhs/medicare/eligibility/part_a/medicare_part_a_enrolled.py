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
    )
    documentation = (
        "Part A coverage in the month. A senior receiving recurring Social Security or "
        "railroad benefits with premium-free Part A is covered automatically, "
        "as are eligible SSDI recipients from their first Medicare month. "
        "SSDI duration assumes continuous payments through December. Anyone else is "
        "covered once enrolled in Medicare, except that a senior buying Part A "
        "must also have Part B. Set false for a Part B-only enrollee."
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.medicare.eligibility
        age_eligible = person("age", year) >= p.min_age
        premium_free = person("is_premium_free_part_a", year)
        # 42 CFR 406.6(b)(2)-(3) requires recurring benefits.
        retirement = (person("social_security", year) > 0) | (
            person("railroad_benefits_excluding_lump_sums", year) > 0
        )
        automatic = age_eligible & premium_free & retirement
        # SSDI brings automatic Part A in month 25, or month one with ALS.
        disability = (
            ~age_eligible
            & person("is_medicare_eligible", year)
            & person("meets_medicare_disability_entitlement", year)
            & ~person("meets_medicare_esrd_entitlement", year)
        )
        has_started = ~person("is_before_medicare_disability_entitlement", period)
        needs_part_b = age_eligible & ~premium_free
        enrolled = person("medicare_enrolled", year) & (
            ~needs_part_b | person("medicare_part_b_enrolled", year)
        )
        return where(disability, has_started, automatic | enrolled)
