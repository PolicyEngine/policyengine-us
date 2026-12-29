from policyengine_us.model_api import *


class me_tanf_part_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Attends secondary school part time for Maine TANF"
    documentation = (
        "Enter true for a secondary pupil who attends less than full time "
        "this month. Leaving this blank or entering false keeps the usual "
        "Maine school and age tests."
    )
    definition_period = MONTH
    default_value = False
    # Rule 124A, Chapter II, Section A(2)(b).
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=2"

    def formula(person, period, parameters):
        # Without a formula, Core carries an earlier report into later months.
        return person.filled_array(False)
