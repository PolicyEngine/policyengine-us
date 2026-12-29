from policyengine_us.model_api import *


class is_premium_free_part_a(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for premium-free Part A"
    documentation = (
        "Whether the person qualifies for premium-free Medicare Part A, "
        "with 40 or more quarters of Medicare-covered employment, or on the "
        "disability or end-stage renal disease route, which have no such test. "
        "Approximately 99% of Medicare beneficiaries qualify for premium-free Part A."
    )
    definition_period = YEAR
    reference = (
        "https://www.cms.gov/newsroom/fact-sheets/2026-medicare-parts-b-premiums-deductibles",
        "https://www.law.cornell.edu/uscode/text/42/426",
        "https://www.law.cornell.edu/uscode/text/42/423#c_1_A",
        "https://www.law.cornell.edu/uscode/text/42/426-1",
        "https://www.law.cornell.edu/cfr/text/42/406.5",
    )
    defined_for = "is_medicare_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicare.part_a
        quarters = person("medicare_quarters_of_coverage", period)
        has_quarters = quarters >= p.premium_free_quarters_threshold
        # 42 U.S.C. 426(b), (h) and 42 CFR 406.5(a)(2) cover disability
        # without premiums. At 65, SSDI recipients meet the insured status
        # test for old-age benefits under 42 U.S.C. 423(c)(1)(A), so the
        # aged entitlement in 426(a)(2)(A) applies without a disability wait.
        min_age = parameters(period).gov.hhs.medicare.eligibility.min_age
        aged_ssdi = (person("age", period) >= min_age) & (
            person("social_security_disability", period) > 0
        )
        disability_entitled = person("meets_medicare_disability_entitlement", period)
        # 42 CFR 406.5(a)(3) lists end-stage renal disease under "Hospital
        # insurance without premiums" too. The input covers 426-1's own insured
        # status test, which is not the 40 quarters.
        esrd_entitled = person("meets_medicare_esrd_entitlement", period)
        return has_quarters | aged_ssdi | disability_entitled | esrd_entitled
