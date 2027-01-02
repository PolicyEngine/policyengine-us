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
        "outside the service period. Blank months and -1 entries share the "
        "remaining annual cost equally before Lifeline, with a floor of zero. "
        "If no bills are entered, each month uses one twelfth of annual cost, "
        "less Lifeline from the month in which calculated Lifeline starts. "
        "In 2024 a home above the ACP income limit uses the cost after "
        "Lifeline in every month."
    )
