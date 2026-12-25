from policyengine_us.model_api import *


class in_tanf_one_third_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Indiana TANF one-third earned income disregard month"
    documentation = (
        "Enter this earner's month in a qualifying disregard period, including "
        "at reapplication. Months 1 through 4 include the $30 and one-third "
        "disregards. Months 5 through 12 include only the $30 disregard and "
        "advance each calendar month, even when unused. Enter 0 when neither "
        "incentive applies. Restart at 1 when a new qualifying period begins. "
        "A negative value uses the enrollment-based calendar-month estimate. "
        "Enter every month: an entry carries forward unchanged."
    )
    unit = "month"
    definition_period = MONTH
    default_value = -1
    # PDF pages 39-40
    reference = "https://www.in.gov/fssa/dfr/files/3400.pdf#page=39"
    defined_for = StateCode.IN
