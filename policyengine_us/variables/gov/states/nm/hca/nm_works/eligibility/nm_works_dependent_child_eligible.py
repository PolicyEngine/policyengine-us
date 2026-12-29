from policyengine_us.model_api import *


class nm_works_dependent_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible dependent child for New Mexico Works"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.nmlegis.gov/Sessions/24%20Regular/final/SB0014.pdf#page=135",
        "https://www.srca.nm.gov/parts/title08/08.102.0420.html",
    )

    def formula_2024_07_01(person, period):
        age = person("age_in_month", period)
        previous_age = person("age_in_month", period.offset(-1))
        # Candidate: us-nm:nm-works-standalone-vocational-training
        stated = person("nm_works_high_school_enrolled", period)
        in_school = person("is_in_secondary_school", period.this_year)
        # Below zero means not stated.
        enrolled = where(stated < 0, in_school, stated > 0)
        turns_19 = (age >= 19) & (age < 20) & (previous_age < 19)
        ordinary_student = enrolled & (((age >= 18) & (age < 19)) | turns_19)
        special_education = (
            enrolled
            & (age >= 18)
            & (age < 22)
            & person("nm_works_receives_special_education", period)
            & person("has_individualized_education_program", period.this_year)
        )
        meets_age_test = (age < 18) | ordinary_student | special_education
        return meets_age_test & person("nm_works_has_qualifying_caretaker", period)
