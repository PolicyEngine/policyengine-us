from policyengine_us.model_api import *


class hi_tanf_part_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Part-time secondary student for Hawaii TANF"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.HI
    # HAR 17-656.1-2 and 17-656.1-6(d).
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=4",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=8",
    )
    documentation = (
        "Enter true if the department treats the student as part time. At 18, "
        "secondary enrollment otherwise counts as full-time study."
    )
