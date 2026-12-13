from policyengine_us.model_api import *


class wa_pte_levies_exempt_for_all_tiers(Variable):
    value_type = float
    entity = TaxUnit
    label = "Washington property tax levies exempt at every senior exemption tier"
    definition_period = YEAR
    unit = USD
    default_value = -1
    documentation = (
        "Pre-exemption dollar amount of the principal residence's levies "
        "exempt under RCW 84.36.381(5)(a) for the collection year, included "
        "in real_estate_taxes and measured on the same assessed value. "
        "Enter 0 if none of the levies qualify, or -1 if the amount is unknown."
    )
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381"
