from policyengine_us.model_api import *


class geothermal_heat_pump_property_expenditures(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified geothermal heat pump property expenditures"
    documentation = "Expenditures for qualified geothermal heat pump property installed on or in connection with a dwelling unit located in the United States and used as a residence by the taxpayer."
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s25D/#d-5"
