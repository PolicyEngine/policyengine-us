from policyengine_us.model_api import *


class fl_sr_student_history_qualifies(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the Florida School Readiness student history requirement"
    documentation = (
        "True if the student has neither terminated school enrollment nor received "
        "a high school diploma, high school equivalency diploma, special diploma, "
        "or certificate of high school completion since turning 18, or since "
        "turning 22 for a student with a disability. Defaults to false when the "
        "student's history is unknown."
    )
    defined_for = StateCode.FL
    reference = "https://www.flsenate.gov/laws/statutes/2025/1002.81"
