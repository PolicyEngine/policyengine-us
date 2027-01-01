from policyengine_us.model_api import *


class fcc_monthly_broadband_cost(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    quantity_type = STOCK
    default_value = -1
    unit = USD
    label = "Monthly broadband bill before Lifeline"
    documentation = (
        "Enter the bill before Lifeline for each known month, including zero "
        "outside the service period. Divide a bill covering several months "
        "equally among those months. Include the bills in annual broadband_cost. "
        "For Lifeline, blank months and -1 entries share the remaining annual "
        "cost before Lifeline equally, with a floor of zero. "
        "If no bills are entered, each month uses one twelfth of annual cost "
        "after Lifeline."
    )
