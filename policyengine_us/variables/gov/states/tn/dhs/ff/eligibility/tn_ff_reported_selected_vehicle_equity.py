from policyengine_us.model_api import *


class tn_ff_reported_selected_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Tennessee Families First reported equity in the vehicle selected for exemption"
    )
    documentation = (
        "Report equity in one qualifying vehicle or zero if none qualifies. "
        "Without vehicle detail, the model estimates equal equity per reported vehicle. "
        "Use -1 for an omitted report."
    )
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.TN
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=2"
