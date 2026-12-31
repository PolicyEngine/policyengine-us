from policyengine_us.model_api import *


class prior_energy_efficient_window_credits(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Prior years energy efficient window credit"
    documentation = "Energy efficient window credits claimed in prior years"
    unit = USD
    reference = "https://uscode.house.gov/us/usc/t26/s25C/"
