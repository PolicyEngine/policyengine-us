from policyengine_us.model_api import *


class ok_tanf_other_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF case other vehicle equity"
    documentation = (
        "Sum of positive equity available to the case in countable vehicles "
        "other than its primary automobile. Enter the case's share of each vehicle."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = (
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os56.pdf#page=115"
    )
