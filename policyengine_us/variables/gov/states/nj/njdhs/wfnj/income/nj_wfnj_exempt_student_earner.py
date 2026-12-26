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
    A middle or secondary school student in the assistance unit. The rule asks
    for full-time school, which the model assumes. It takes people aged 5 to 17
    to be in school unless is_in_k12_school says otherwise. An entry for one
    person makes everybody without an entry count as not in school. At 18,
    is_in_secondary_school decides.
    """

    def formula(person, period, parameters):
        year = period.this_year
        in_school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        return (
            in_school
            & person("nj_wfnj_dependent_child", period)
            & person("nj_wfnj_unit_member", period)
        )
