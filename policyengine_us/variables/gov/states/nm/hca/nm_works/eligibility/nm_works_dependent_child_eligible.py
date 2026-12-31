from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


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
        # Read dated answers only. Core can carry December into January,
        # or replace a pupil's answer when another pupil reports a change.
        school = "nm_works_high_school_enrolled"
        year = period.this_year
        enrolled = person("is_in_secondary_school", year)
        if has_input_for_period(person.simulation, school, year):
            annual = person(school, year)
            enrolled = where(annual < 0, enrolled, annual > 0)
        for month in year.get_subperiods(MONTH)[: period.start.month]:
            if has_input_for_period(person.simulation, school, month):
                stated = person(school, month)
                enrolled = where(stated < 0, enrolled, stated > 0)
        turns_19 = (age >= 19) & (age < 20) & (previous_age < 19)
        ordinary_student = enrolled & (((age >= 18) & (age < 19)) | turns_19)
        # 27-2B-3(E)(3) NMSA asks for the services, not for high school.
        special_education = (
            (age >= 18)
            & (age < 22)
            & person("nm_works_receives_special_education", period)
            & person("has_individualized_education_program", period.this_year)
        )
        meets_age_test = (age < 18) | ordinary_student | special_education
        return meets_age_test & person("nm_works_has_qualifying_caretaker", period)
