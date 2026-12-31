from policyengine_us.model_api import *


class farm_income(Variable):
    value_type = float
    entity = Person
    label = "farm income"
    unit = USD
    documentation = "Income averaging for farmers and fishermen. Schedule J. Seperate from QBI and self-employment income."
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s1301/"
    uprating = "calibration.gov.irs.soi.farm_income_per_capita"
