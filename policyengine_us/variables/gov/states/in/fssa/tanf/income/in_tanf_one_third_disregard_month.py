from policyengine_us.model_api import *


class in_tanf_one_third_disregard_month(Variable):
    value_type = int
    entity = SPMUnit
    label = "Indiana TANF one-third earned income disregard month"
    documentation = (
        "Enter the one-based month in the family's current consecutive "
        "disregard period, or 0 when the one-third disregard does not apply. "
        "Restart at 1 when a new qualifying period begins. If omitted, "
        "eligibility uses the calendar-month proxy and its existing rate."
    )
    unit = "month"
    definition_period = MONTH
    default_value = -1
    reference = "https://www.in.gov/fssa/dfr/files/3400.pdf#page=40"
    defined_for = StateCode.IN
