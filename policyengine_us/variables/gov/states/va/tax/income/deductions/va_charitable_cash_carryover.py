from policyengine_us.model_api import *


class va_charitable_cash_carryover(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia cash charitable contribution carryover to 50% limit organizations"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.irs.gov/pub/irs-prior/p526--2025.pdf#page=28"
    documentation = (
        "Unused cash gifts available to carry into this year that share the same "
        "percentage limit as current cash gifts to 50% limit organizations. "
        "Enter current cash contributions separately."
    )
