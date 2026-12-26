from policyengine_us.model_api import *


class wy_ssp_gambling_winnings_deductions(Variable):
    value_type = float
    entity = Person
    label = "Gambling winnings deductions for Wyoming State Supplemental Payments"
    definition_period = MONTH
    unit = USD
    documentation = (
        "For the cash prizes entered in wy_ssp_monthly_gambling_winnings for "
        "the month, enter the sum of legal fees required to make the winnings "
        "available and amounts the payer designates for medical expenses. Cap "
        "each deduction at its payment before summing."
    )
    reference = "https://ecom.wyo.gov/m200-definition-of-terms"

    def formula(person, period, parameters):
        return 0
