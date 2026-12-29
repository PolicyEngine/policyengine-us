from policyengine_us.model_api import *


class meets_medicare_disability_entitlement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the annual Medicare disability waiting period screen"
    definition_period = YEAR
    documentation = (
        "Annual eligibility counts a completed waiting period. Monthly coverage "
        "starts in the following month, or the first SSDI month with ALS."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/426#b",
        "https://www.law.cornell.edu/cfr/text/42/406.12",
    )

    def formula(person, period, parameters):
        # 42 U.S.C. 426(b): entitled to Social Security disability benefits for
        # 24 calendar months. The subsection has no quarters of coverage test.
        # 426(h) drops the 24 months for a person with ALS, who still needs the
        # benefits. Immigration status is tested in is_medicare_eligible.
        p = parameters(period).gov.hhs.medicare.eligibility
        gets_ssdi = person("social_security_disability", period) > 0
        months = person("months_receiving_social_security_disability", period)
        return gets_ssdi & (
            (months >= p.min_months_receiving_social_security_disability)
            | person("has_als", period)
        )
