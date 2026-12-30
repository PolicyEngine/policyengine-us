from policyengine_us.model_api import *


class ny_drive_clean_vehicle_cost(Variable):
    value_type = float
    entity = Household
    label = "Manufacturer's suggested base price of a qualifying vehicle before options and delivery"
    documentation = "Manufacturer's suggested base retail price (base MSRP) of the qualifying vehicle for the New York Drive Clean rebate program, before options and delivery charges."
    unit = USD
    definition_period = YEAR
    reference = "https://www.nyserda.ny.gov/-/media/Project/Nyserda/Files/Programs/Drive-Clean-NY/implementation-manual.pdf#page=8"
