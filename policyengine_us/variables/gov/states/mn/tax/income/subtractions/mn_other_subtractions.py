from policyengine_us.model_api import *


class mn_other_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota other subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    documentation = (
        "Minnesota subtractions from federal adjusted gross income reported on "
        "Schedule M1M, Line 43 (Total subtractions), entered as a positive amount, "
        "excluding subtractions PolicyEngine calculates separately and the "
        "subtractions entered in mn_subtractions_included_in_amt."
    )
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1m-25.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1m-26_0.pdf#page=2",
    )
