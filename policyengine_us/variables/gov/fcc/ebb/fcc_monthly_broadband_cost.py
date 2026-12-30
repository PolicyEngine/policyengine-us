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
        "outside the service period. A blank or -1 uses one twelfth of annual "
        "cost after Lifeline for that month only."
    )
