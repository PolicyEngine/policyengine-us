from policyengine_us.model_api import *


class household_vehicles_equity(Variable):
    value_type = float
    entity = Household
    label = "Vehicle equity"
    documentation = (
        "Net equity in household vehicles after secured vehicle debt. "
        "Negative infinity indicates missing equity."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -np.inf
    uprating = "gov.bls.cpi.cpi_u"
