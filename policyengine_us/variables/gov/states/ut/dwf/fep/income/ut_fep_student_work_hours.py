from policyengine_us.model_api import *


class ut_fep_student_work_hours(Variable):
    value_type = float
    entity = Person
    label = "Hours worked in the month for Utah FEP student earnings exclusion"
    unit = "hour"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125"
    defined_for = StateCode.UT
    documentation = (
        "Report hours worked in the given month. Defaults to the person's "
        "average monthly hours worked for the year."
    )

    def formula(person, period, parameters):
        return person("monthly_hours_worked", period.this_year)
