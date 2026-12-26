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
        "https://www.law.cornell.edu/uscode/text/42/426#b",
        "https://www.law.cornell.edu/uscode/text/42/426-1",
        "https://www.law.cornell.edu/cfr/text/42/406.5",
    )
    defined_for = "is_medicare_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicare.part_a
        quarters = person("medicare_quarters_of_coverage", period)
        has_quarters = quarters >= p.premium_free_quarters_threshold
        # 42 U.S.C. 426(b) entitles a person to Part A after 24 months of
        # Social Security disability benefits, or from the first month with ALS
        # (426(h)), with no quarters test, and no premium is charged on that
        # entitlement (42 CFR 406.5(a)(2)). The route has no age limit here, as
        # in is_medicare_eligible: from 65 the person is entitled under 42
        # U.S.C. 426(a).
        disability_entitled = person("meets_medicare_disability_entitlement", period)
        # 42 CFR 406.5(a)(3) lists end-stage renal disease under "Hospital
        # insurance without premiums" too. The input covers 426-1's own insured
        # status test, which is not the 40 quarters.
        esrd_entitled = person("meets_medicare_esrd_entitlement", period)
        return has_quarters | disability_entitled | esrd_entitled
