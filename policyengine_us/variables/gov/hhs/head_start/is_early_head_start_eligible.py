from policyengine_us.model_api import *


class is_early_head_start_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Early Head Start program"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-45/section-1302.12#p-1302.12(b)(1)",
        "https://www.hhs.gov/answers/programs-for-families-and-children/how-can-i-get-my-child-into-head-start/index.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.head_start

        age = person("age", period)
        # 45 CFR 1302.12(b)(1) lets a child stay in Early Head Start while
        # transitioning to Preschool. A child attends one program at a time,
        # so a child who meets the Preschool age test counts only there.
        preschool_age_eligible = person("is_head_start_age_eligible", period)
        eligible_child = (age < p.early_head_start.age_limit) & ~preschool_age_eligible
        is_age_eligible = eligible_child | person("is_pregnant", period)
        is_program_eligible = person("is_head_start_categorically_eligible", period)
        is_income_eligible = person("is_head_start_income_eligible", period)

        return is_age_eligible & (is_income_eligible | is_program_eligible)
