from policyengine_us.model_api import *


class is_head_start_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Head Start Preschool age requirements"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-45/section-1302.12#p-1302.12(b)(2)"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.head_start
        age = person("age", period)
        age_at_cutoff = person("head_start_age_at_public_school_cutoff", period)
        compulsory_age = person("head_start_compulsory_school_age", period)

        # A child may already meet the minimum or reach it by the school cutoff.
        meets_minimum = max_(age, age_at_cutoff) >= p.minimum_preschool_age
        maximum_age = where(
            compulsory_age >= 0, compulsory_age, p.default_maximum_preschool_age
        )
        # The upper limit includes the full year at the compulsory age.
        return meets_minimum & (np.floor(age) <= maximum_age)
