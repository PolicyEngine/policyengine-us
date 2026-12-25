from policyengine_us.model_api import *


class tn_ff_reported_selected_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Tennessee Families First reported equity in the vehicle selected for exemption"
    )
    documentation = (
        "Report equity in one qualifying vehicle or zero if none qualifies. "
        "Without it, a unit that is the whole household gets an equal share of "
        "equity per vehicle the household owns. In shared housing the unit's "
        "total counts as one vehicle, so enter this when it owns more than one. "
        "Use -1 for an omitted report."
    )
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.TN
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=2"
