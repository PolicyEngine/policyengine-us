from policyengine_us.model_api import *


class medicare_part_a_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in Medicare Part A"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/426#a",
        "https://www.law.cornell.edu/cfr/text/42/406.6",
        "https://www.law.cornell.edu/cfr/text/42/406.10",
        "https://www.law.cornell.edu/uscode/text/42/1395i-2#a",
        "https://www.law.cornell.edu/cfr/text/42/406.20",
    )
    documentation = (
        "Part A coverage in the month. A senior with premium-free Part A who "
        "receives Social Security is covered without applying. Anyone else is "
        "covered once enrolled in Medicare, except that a senior buying Part A "
        "must also have Part B. Set false for a Part B-only enrollee."
    )

    def formula(person, period, parameters):
        year = period.this_year
        min_age = parameters(period).gov.hhs.medicare.eligibility.min_age
        age_eligible = person("age", year) >= min_age
        premium_free = person("is_premium_free_part_a", year)
        # 42 U.S.C. 426(a) and 42 CFR 406.6(b)(2)-(3): a senior entitled to
        # monthly Social Security benefits is entitled to Part A without
        # applying. Other seniors with premium-free eligibility must apply
        # (42 CFR 406.6(c)(4), 406.10), and premium payers must enroll.
        automatic = age_eligible & premium_free & (person("social_security", year) > 0)
        needs_part_b = age_eligible & ~premium_free
        enrolled = person("medicare_enrolled", year) & (
            ~needs_part_b | person("medicare_part_b_enrolled", year)
        )
        return automatic | enrolled
