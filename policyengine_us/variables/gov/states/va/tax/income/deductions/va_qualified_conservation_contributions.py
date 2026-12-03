from policyengine_us.model_api import *


class va_qualified_conservation_contributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia qualified conservation contributions subject to the 50% AGI limit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.irs.gov/pub/irs-prior/p526--2025.pdf#page=24"
    documentation = (
        "Qualifying conservation gifts, including eligible carryovers, subject to "
        "the 50% of AGI limit before subtracting other charitable deductions. "
        "Exclude these amounts from other charitable gift inputs."
    )
