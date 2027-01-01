from policyengine_us.model_api import *


class farm_operations_income(Variable):
    value_type = float
    entity = Person
    label = "farm operations income"
    unit = USD
    documentation = "Income from active farming operations. Schedule F. Do not include this income in self-employment income."
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s199A/#c-3-A"
    uprating = "calibration.gov.irs.soi.farm_income_per_capita"
