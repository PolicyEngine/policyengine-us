from policyengine_us.model_api import *


class va_qualified_farmer_conservation_contributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia qualified farmer and rancher conservation contributions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.irs.gov/pub/irs-prior/p526--2025.pdf#page=23"
    documentation = (
        "Qualifying conservation gifts, including eligible carryovers, subject to "
        "the 100% of AGI limit for qualified farmers and ranchers before "
        "subtracting other charitable deductions. Exclude these amounts from "
        "other charitable gift inputs."
    )
