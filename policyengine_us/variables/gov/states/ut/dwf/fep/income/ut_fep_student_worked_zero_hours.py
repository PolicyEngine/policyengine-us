from policyengine_us.model_api import *


class ut_fep_student_worked_zero_hours(Variable):
    value_type = bool
    entity = Person
    label = "Student confirmed no hours worked this month for Utah FEP"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125"
    defined_for = StateCode.UT
    documentation = (
        "Mark true to distinguish zero hours worked from missing hours when "
        "a student receives earnings in a month without working."
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
