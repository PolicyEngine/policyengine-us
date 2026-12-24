from policyengine_us.model_api import *


class mi_fip_meets_dependent_child_age_limit(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Michigan FIP dependent child age and school criteria"
    definition_period = YEAR
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/210.pdf#page=2"
    )
    defined_for = StateCode.MI

    def formula(person, period, parameters):
        # An 18-year-old must attend high school, or an equivalent program, full
        # time. At 18, is_full_time_student is false unless it is entered.
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", period) & person(
            "is_full_time_student", period
        )
        return person("age", period) < where(student, p.student, p.non_student)
