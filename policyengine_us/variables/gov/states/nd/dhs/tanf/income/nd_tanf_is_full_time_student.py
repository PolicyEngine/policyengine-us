from policyengine_us.model_api import *


class nd_tanf_is_full_time_student(Variable):
    value_type = bool
    entity = Person
    label = "Full-time elementary or high school student for North Dakota TANF"
    documentation = (
        "Supply monthly status when attendance is known. Otherwise the model "
        "takes ages 5 to 17 as in school full-time unless is_in_k12_school or "
        "is_full_time_student says otherwise. This covers only the earnings rule: "
        "whether an 18-year-old counts as a child still depends on "
        "is_in_secondary_school. An entry for one person sets everybody without an "
        "entry to false, so enter it for each person in the run. "
        "The same holds for the two yearly inputs."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=33"

    def formula(person, period, parameters):
        year = period.this_year
        college = person("is_full_time_college_student", year)
        in_school = person("is_in_secondary_school", year) | (
            person("is_in_k12_school", year) & ~college
        )
        return in_school & person("is_full_time_student", year)
