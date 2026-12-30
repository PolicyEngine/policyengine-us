from policyengine_us.model_api import *


class paid_more_than_half_home_costs(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Filer paid more than half the cost of maintaining the qualifying home"
    documentation = """
    For head of household status, count the cost of keeping up the home,
    including a qualifying parent's separate home. The model assumes this
    test is met unless the filer reports otherwise.
    """
    default_value = True
    reference = (
        "https://uscode.house.gov/us/usc/t26/s2/#b",
        "https://uscode.house.gov/us/usc/t26/s7703/#b-2",
    )
