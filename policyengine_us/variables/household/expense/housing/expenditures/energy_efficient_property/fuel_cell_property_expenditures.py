from policyengine_us.model_api import *


class fuel_cell_property_expenditures(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified fuel cell property expenditures"
    documentation = "Expenditures for qualified fuel cell property installed on or in connection with a dwelling unit located in the United States and used as a principal residence by the taxpayer."
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s25D/#d-3"
