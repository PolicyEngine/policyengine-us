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
        "month received. An amount entered for the whole year counts one "
        "twelfth in each month. Leave out in-kind prizes with no cash option. "
        "Enter the same prizes in gambling_winnings for taxes. The payment's "
        "income test does not count winnings entered only there, because "
        "that annual total does not give the month of receipt. So enter every "
        "month with winnings here: a month left out counts as having none."
    )
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=7",
        "https://ecom.wyo.gov/m200-definition-of-terms",
    )

    def formula(person, period, parameters):
        # A prize applies only in the month reported.
        return 0
