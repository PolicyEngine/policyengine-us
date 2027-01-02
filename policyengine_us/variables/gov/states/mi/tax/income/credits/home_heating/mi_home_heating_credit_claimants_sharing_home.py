from policyengine_us.model_api import *


class mi_home_heating_credit_claimants_sharing_home(Variable):
    value_type = int
    entity = TaxUnit
    label = "Michigan home heating credit claimants sharing the home"
    documentation = (
        "How many claimants share the home, this return included. "
        "Count each single adult who owns a share of the home or has a "
        "contract to pay rent, and a married couple once. "
        "Leave it at 1 if nobody else there can claim the credit."
    )
    definition_period = YEAR
    default_value = 1
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-527a",
        "https://taxsim.nber.org/historical_state_tax_forms/MI/2025/MI-1040CR-7%20Book.pdf#page=5",
    )
