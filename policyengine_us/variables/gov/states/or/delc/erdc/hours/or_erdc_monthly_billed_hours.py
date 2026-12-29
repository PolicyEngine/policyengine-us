from policyengine_us.model_api import *


MISSING_HOURS = 1_000_000.0


class or_erdc_monthly_billed_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    # Dividing a yearly entry by 12 would also divide the default that marks a
    # missing entry, so an entry for a year is each month's hours.
    set_input = None
    unit = "hour"
    label = "Oregon ERDC hours of care billed for the month"
    # One million hours is outside the range of a monthly bill and denotes
    # missing input. Zero is a valid bill.
    default_value = MISSING_HOURS
    reference = "https://www.oregon.gov/delc/providers/CCLD_Library/CCLD-1039-ERDC-Provider-Guide-EN.pdf#page=35"
