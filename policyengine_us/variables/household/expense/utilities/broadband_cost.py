from policyengine_us.model_api import *


class broadband_cost(Variable):
    value_type = float
    entity = SPMUnit
    label = "Broadband cost"
    unit = USD
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
