from policyengine_us.model_api import *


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
        in_college = person("is_full_time_college_student", period)
        in_k12 = person("is_in_k12_school", period)
        return in_college | in_k12
