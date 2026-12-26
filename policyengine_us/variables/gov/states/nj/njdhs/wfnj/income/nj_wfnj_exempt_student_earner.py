from policyengine_us.model_api import *


class nj_wfnj_exempt_student_earner(Variable):
    value_type = bool
    entity = Person
    label = "Student whose earnings are exempt for New Jersey WFNJ"
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-3.19(a)7
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=127"
    documentation = """
    A middle or secondary school student, by is_in_secondary_school or
    nj_wfnj_is_middle_school_student. The rule asks for full-time school, which
    the model assumes. is_in_k12_school isn't enough: by default it takes
    everybody of 5 to 17 as a pupil, also in elementary school or after leaving
    school. The earnings are left out where nj_wfnj_family_settled is true.
    """

    def formula(person, period, parameters):
        year = period.this_year
        student = person("is_in_secondary_school", year) | person(
            "nj_wfnj_is_middle_school_student", year
        )
        return student & person("nj_wfnj_dependent_child", period)
