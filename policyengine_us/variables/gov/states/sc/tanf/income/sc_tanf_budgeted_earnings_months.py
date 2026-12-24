from policyengine_us.model_api import *


class sc_tanf_budgeted_earnings_months(Variable):
    value_type = int
    entity = Person
    label = "South Carolina TANF budgeted earnings months"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20114.pdf#page=217",
        "https://dss.sc.gov/media/3zzhudmx/tanf-policy-manual-volume-68.pdf#page=131",
    )
    documentation = (
        "Enter the number of months in the person's applicable South Carolina "
        "TANF budgeted earnings history, including the current month. "
        "Enter a positive count separately for each budgeted earnings month. "
        "The disregard uses the calendar month when the count is missing."
    )

    # Months without budgeted earnings leave the count unchanged.
    # Starting a new disregard period after a break in receipt requires a
    # separate eligibility determination under 114-1150(C)(1)'s 24-month limit.
    def formula(person, period, parameters):
        return period.start.month
