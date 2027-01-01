from policyengine_us.model_api import *


class wa_qualified_charitable_donations(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Donations qualifying for Washington's capital gains deduction"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "Report the year's gifts eligible under section 170(c) to organizations "
        "principally directed or managed in Washington under the original law, "
        "and principally directed and managed there under the 2025 amendment. "
        "For the transition year apply the rule in force on each gift date. "
        "Enter zero if none qualify. An omitted amount uses total donations."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.080",
        "https://lawfilesext.leg.wa.gov/biennium/2021-22/Pdf/Bills/Session%20Laws/Senate/5096-S.SL.pdf#page=11",
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/Senate/5314-S.SL.pdf#page=11",
    )
