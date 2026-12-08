from policyengine_us.model_api import *


class ok_tanf_primary_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF case primary automobile equity"
    documentation = (
        "Available equity in the case's primary automobile before the TANF exclusion. "
        "Enter zero if the case has no positive equity in that automobile. "
        "The default of -1 means the equity was not reported."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.OK
    reference = (
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os56.pdf#page=115"
    )
