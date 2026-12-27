from policyengine_us.model_api import *


class health_savings_account_ald(Variable):
    value_type = float
    entity = TaxUnit
    label = "Health savings account ALD"
    unit = USD
    documentation = "Above-the-line deduction from gross income for health savings account expenses."
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s223/"
