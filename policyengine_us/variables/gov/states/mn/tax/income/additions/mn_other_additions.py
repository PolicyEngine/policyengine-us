from policyengine_us.model_api import *


class mn_other_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota other additions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    documentation = (
        "Minnesota additions to federal adjusted gross income reported on "
        "Schedule M1M, Line 12 (Total additions), entered as a positive amount, "
        "excluding additions PolicyEngine calculates separately and the "
        "additions entered in mn_additions_included_in_amt."
    )
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1m-25.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1m-26_0.pdf#page=1",
    )
