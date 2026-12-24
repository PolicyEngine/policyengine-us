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
        "month received. If providing the full-year gross total in "
        "gambling_winnings, include these amounts in that total. The model "
        "subtracts wy_ssp_noncash_gambling_winnings and spreads any remaining "
        "annual cash winnings evenly over the year."
    )
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=7",
        "https://ecom.wyo.gov/m200-definition-of-terms",
    )

    def formula(person, period, parameters):
        # A prize applies only in the month reported.
        return 0
