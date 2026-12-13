from policyengine_us.model_api import *


class mn_cwfc_maximum(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child and working family credits before the phase-out"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0661#stat.290.0661.4",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cwfc-25.pdf#page=1",
    )
    defined_for = StateCode.MN
    adds = ["mn_cwfc_wfc_amount", "mn_cwfc_ctc_amount"]
