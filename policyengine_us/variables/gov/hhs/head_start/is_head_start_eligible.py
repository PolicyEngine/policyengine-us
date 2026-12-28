from policyengine_us.model_api import *


class is_head_start_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Head Start program"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-45/section-1302.12#p-1302.12(b)(2)",
        "https://www.hhs.gov/answers/programs-for-families-and-children/how-can-i-get-my-child-into-head-start/index.html",
    )

    def formula(person, period, parameters):
        is_age_eligible = person("is_head_start_age_eligible", period)
        is_program_eligible = person("is_head_start_categorically_eligible", period)
        is_income_eligible = person("is_head_start_income_eligible", period)

        return is_age_eligible & (is_income_eligible | is_program_eligible)
