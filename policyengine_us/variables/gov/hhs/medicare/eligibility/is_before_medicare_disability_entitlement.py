from policyengine_us.model_api import *


class is_before_medicare_disability_entitlement(Variable):
    value_type = bool
    entity = Person
    label = "Month precedes Medicare entitlement on the disability route"
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/uscode/text/42/426#b"
    documentation = (
        "For monthly savings programs, treat the reported duration as continuous "
        "SSDI receipt through December. If an ALS recipient reports no duration, "
        "assume benefits were already in payment in January."
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.medicare.eligibility
        disability_only = (
            person("meets_medicare_disability_entitlement", year)
            & (person("age", year) < p.min_age)
            & ~person("meets_medicare_esrd_entitlement", year)
        )
        duration = person("months_receiving_social_security_disability", year)
        months = duration - (MONTHS_IN_YEAR - period.start.month)
        # 42 U.S.C. 426(b), (h): month 25 for SSDI, month one for ALS.
        wait = where(
            person("has_als", year),
            0,
            p.min_months_receiving_social_security_disability,
        )
        return disability_only & (duration > 0) & (months <= wait)
