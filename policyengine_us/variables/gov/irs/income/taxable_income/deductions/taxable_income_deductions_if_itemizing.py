from policyengine_us.model_api import *


class taxable_income_deductions_if_itemizing(Variable):
    value_type = float
    entity = TaxUnit
    label = "Deductions if itemizing"
    unit = USD
    reference = "https://uscode.house.gov/us/usc/t26/s63/"
    definition_period = YEAR

    adds = "gov.irs.deductions.deductions_if_itemizing"
