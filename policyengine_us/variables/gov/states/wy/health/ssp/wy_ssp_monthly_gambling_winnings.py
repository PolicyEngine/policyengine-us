from policyengine_us.model_api import *


class wy_ssp_monthly_gambling_winnings(Variable):
    value_type = float
    entity = Person
    label = (
        "Gross monthly cash gambling winnings for Wyoming State Supplemental Payments"
    )
    definition_period = MONTH
    unit = USD
    documentation = (
        "Enter cash gambling winnings, including lottery prizes, in the "
        "month received. Enter zero for a month without winnings. An amount "
        "entered here for the whole year counts one twelfth in each month. "
        "Include these amounts in gambling_winnings. After subtracting "
        "wy_ssp_noncash_gambling_winnings and the cash entered here, one "
        "twelfth of the remaining annual winnings counts in each month "
        "that is not entered as zero."
    )
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=7",
        "https://ecom.wyo.gov/m200-definition-of-terms",
    )

    def formula(person, period, parameters):
        # A prize applies only in the month reported.
        return 0
