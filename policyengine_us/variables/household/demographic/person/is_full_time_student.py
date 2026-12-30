from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    entered_for,
)


def full_time_for_child_care(person, year):
    """Keep the attendance default for children beside another child's entry."""
    full_time = person("is_full_time_student", year)
    entered = entered_for(person, "is_full_time_student", year)
    # A direct array supplies every answer. Only a mixed situation needs
    # the school-based default restored in rows Core filled with False.
    if not entered.any() or entered.all():
        return full_time
    return where(entered, full_time, school_attendance_default(person, year))


def school_attendance_default(person, year):
    return (
        person("is_full_time_college_student", year)
        | person("is_in_k12_school", year)
        | person("is_in_secondary_school", year)
    )


class is_full_time_student(Variable):
    value_type = bool
    entity = Person
    label = "Is a full time student"
    documentation = """
    Whether this person studies full time, in school or college. Without an entry,
    this is true for everybody whom is_in_k12_school or is_full_time_college_student
    names. If is_in_k12_school isn't entered either, that is everybody of 5 to 17.
    Enter false for somebody who goes to school part-time, because
    some benefit rules cover only full-time students. An entry for one person makes
    this false for everybody without one, so then enter true for each full-time
    student.
    """
    definition_period = YEAR

    def formula(person, period, parameters):
        # is_in_k12_school is imputed only through age 17, so a secondary
        # school student aged 18 or older is captured through
        # is_in_secondary_school. Attendance is taken as full time, as it is
        # for K-12; a caller records part-time attendance by setting
        # is_full_time_student to false.
        return school_attendance_default(person, period)
