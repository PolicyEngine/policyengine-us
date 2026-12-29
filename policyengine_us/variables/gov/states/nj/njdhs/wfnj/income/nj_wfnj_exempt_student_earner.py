from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    entered_for,
)

# Impute attendance between the school leaving age and adulthood.
LEAVING_AGE = 16
ADULT_AGE = 18


class nj_wfnj_exempt_student_earner(Variable):
    value_type = bool
    entity = Person
    label = "Student whose earnings are exempt for New Jersey WFNJ"
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-3.19(a)7
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=127"
    documentation = """
    Only settled families leave out a full-time middle or secondary pupil's pay.
    Under N.J.A.C. 10:90-3.19(a)7, assume full-time attendance for dependent
    nonparents aged 16 or 17. Their own is_full_time_student=false always
    defeats this presumption. Their is_in_k12_school=false does so only without
    positive middle or secondary school evidence. Blank histories and false
    school defaults cannot distinguish a pupil from a school leaver. The rule
    does not expressly address equivalent training alone.
    At 18 a part-time pupil is outside the settled unit.

    For other pupils use is_in_secondary_school or nj_wfnj_is_middle_school_student
    and require full-time attendance if the full-time field is supplied.
    """

    def formula(person, period, parameters):
        year = period.this_year
        school_evidence = person("is_in_secondary_school", year) | person(
            "nj_wfnj_is_middle_school_student", year
        )
        student = school_evidence
        # (a)7i: "children who are full-time students".
        if has_input_for_period(person.simulation, "is_full_time_student", year):
            student = student & person("is_full_time_student", year)
        age = person("age", year)
        teen = (age >= LEAVING_AGE) & (age < ADULT_AGE) & ~person("is_parent", year)
        out_of_school = entered_for(person, "is_in_k12_school", year) & ~person(
            "is_in_k12_school", year
        )
        part_time = entered_for(person, "is_full_time_student", year) & ~person(
            "is_full_time_student", year
        )
        full_time = where(
            teen, (school_evidence | ~out_of_school) & ~part_time, student
        )
        return full_time & person("nj_wfnj_dependent_child", period)
