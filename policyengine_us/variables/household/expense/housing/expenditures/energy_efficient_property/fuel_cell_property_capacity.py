from policyengine_us.model_api import *


class fuel_cell_property_capacity(Variable):
    value_type = float
    entity = TaxUnit
    label = "Capacity of purchased fuel cells"
    documentation = "Kilowatts of capacity of qualified fuel cell properties purchased."
    unit = "kW"
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s25D/#b-1"
