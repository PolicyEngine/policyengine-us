from policyengine_us.model_api import *


class homeowners_association_fees(Variable):
    value_type = float
    entity = SPMUnit
    label = "Homeowners association fees"
    unit = USD
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
