from policyengine_us.model_api import *


class aca_take_up_reference_coshare(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA Marketplace take-up reference benchmark co-share"
    documentation = (
        "Reference-year statutory out-of-pocket co-share of the benchmark "
        "Silver premium, max(0, aca_ptc_slcsp - aca_ptc_before_filing_gate) / "
        "aca_ptc_slcsp, clipped to [0, 1] (1.0 when unsubsidized). Used as "
        "the co-share anchor in effective_takes_up_aca."
    )
    unit = "/1"
    definition_period = YEAR
    default_value = 0.0
