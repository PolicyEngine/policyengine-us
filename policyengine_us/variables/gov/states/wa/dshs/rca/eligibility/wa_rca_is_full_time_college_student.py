from policyengine_us.model_api import *


class wa_rca_is_full_time_college_student(Variable):
    value_type = bool
    entity = Person
    label = "Full-time student in higher education for Washington RCA"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-400-0030",
        # RCW 28B.10.016(4): technical colleges are institutions of higher
        # education.
        "https://app.leg.wa.gov/rcw/default.aspx?cite=28B.10.016",
    )

    def formula(person, period, parameters):
        year = period.this_year
        # Attending a technical institution shows neither the level nor the
        # intensity of study, so read both.
        technical_college = person("technical_institution_student", year) & ~person(
            "is_in_secondary_school", year
        )
        return person("is_full_time_college_student", year) | (
            technical_college & person("is_full_time_student", year)
        )
