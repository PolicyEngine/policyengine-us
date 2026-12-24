from policyengine_us.model_api import *


class tn_ff_reported_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First reported total vehicle equity"
    documentation = (
        "Sum the positive equity of each vehicle owned by this unit. "
        "Supply unit amounts in shared housing. "
        "If omitted, a single-unit household uses household vehicle equity. "
        "Use -1 for an omitted report."
    )
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.TN
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=2"
