from policyengine_us.model_api import *


class aca_take_up_reference_net_premium_share(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA Marketplace take-up reference net Silver premium share of MAGI"
    documentation = (
        "Reference-year statutory benchmark net Silver premium as a share of "
        "MAGI, max(0, aca_ptc_slcsp - aca_ptc_before_filing_gate) / "
        "max(aca_magi, aca_fpg, 1), clipped to [0, 1]. Used as the price "
        "anchor in effective_takes_up_aca."
    )
    unit = "/1"
    definition_period = YEAR
    default_value = 0.0
