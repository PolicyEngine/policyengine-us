from policyengine_us.model_api import *


class nh_medicaid_ltss_elects_six_month_in_and_out(Variable):
    value_type = bool
    entity = Person
    label = "New Hampshire Medicaid LTSS elects six-month in-and-out budget period"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates whether a New Hampshire medically needy applicant elects "
        "a six-month in-and-out spenddown budget period instead of a single "
        "calendar-month budget under N.H. Code Admin. R. He-W 878.01."
    )
    reference = "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-W-878.01"

    def formula(person, period, parameters):
        return False
