from policyengine_us.model_api import *


class ca_oc_general_relief_exempt_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Equity of the exempt Orange County General Relief vehicle"
    documentation = (
        "The largest individual net vehicle value within the exemption limit. "
        "Supply zero if no vehicle qualifies. This input identifies the one "
        "vehicle to exclude from total vehicle equity. A value of -1 means "
        "the exempt vehicle equity is unknown."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    defined_for = "in_oc"
    default_value = -1
    reference = "https://www.ssa.ocgov.com/sites/ssa/files/2023-04/GR%20Reg%20SECTION%2060%20-%20Approved%20-%20March%202023_0.pdf#page=2"
