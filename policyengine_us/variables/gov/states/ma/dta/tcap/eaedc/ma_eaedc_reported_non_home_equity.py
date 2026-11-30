from policyengine_us.model_api import *


class ma_eaedc_reported_non_home_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC filing unit's reported non-home real-estate equity"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MA
    default_value = -1
    # PDF pages 8-9, 11
    reference = "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/olg%20docs/regulations/tcap/704.pdf#page=8"
    documentation = (
        "Report accessible equity after liens in non-home real estate, including "
        "rentals, for the EAEDC filing unit. Include only the filing unit's share "
        "of jointly owned property. Report zero when the unit has no accessible "
        "equity. A reported balance carries forward until updated. Report changes "
        "in the month they occur. If there is no report or the value is -1, use "
        "household equity only when the filing unit comprises the whole household."
    )
