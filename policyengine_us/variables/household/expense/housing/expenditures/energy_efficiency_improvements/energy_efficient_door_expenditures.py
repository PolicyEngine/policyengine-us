from policyengine_us.model_api import *


class energy_efficient_door_expenditures(Variable):
    value_type = float
    entity = TaxUnit
    label = "Energy efficient door expenditures"
    documentation = "Expenditures on exterior doors that meet version 6.0 Energy Star program requirements."
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s25C/#c-2-B",
        "https://uscode.house.gov/us/usc/t26/s25C/#c-3-C",
    )
