from policyengine_us.model_api import *


class nc_tanf_timely_graduation_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Last month of North Carolina Work First high school eligibility"
    documentation = (
        "Enter the expected high school graduation month (January = 1) only "
        "if graduation is expected by the month of the 19th birthday. Enter "
        "12 for attendance through December with timely graduation next year. "
        "Leave blank when timely graduation is unknown."
    )
    reference = "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=12"
