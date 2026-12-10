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
        p = parameters(period).gov.hhs.head_start

        age = person("age", period)
        age_at_cutoff = person("head_start_age_at_public_school_cutoff", period)
        compulsory_school_age = person("head_start_compulsory_school_age", period)
        minimum_age = p.minimum_preschool_age

        # 45 CFR 1302.12(b)(2)(i) allows children to turn three by the cutoff.
        turns_three_by_cutoff = (age < minimum_age) & (age_at_cutoff >= minimum_age)
        # Apply the cutoff to the lower bound while retaining the default upper bound.
        age_for_default_range = where(turns_three_by_cutoff, minimum_age, age)

        # 45 CFR 1302.12(b)(2)(ii) includes the applicable compulsory age.
        is_age_eligible = where(
            compulsory_school_age >= 0,
            ((age >= minimum_age) | turns_three_by_cutoff)
            & (age <= compulsory_school_age),
            p.age_range.calc(age_for_default_range),
        )
        is_program_eligible = person("is_head_start_categorically_eligible", period)
        is_income_eligible = person("is_head_start_income_eligible", period)

        return is_age_eligible & (is_income_eligible | is_program_eligible)
