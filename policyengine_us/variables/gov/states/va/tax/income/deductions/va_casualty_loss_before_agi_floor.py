from policyengine_us.model_api import *


class va_casualty_loss_before_agi_floor(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia deductible casualty and theft losses before the AGI floor"
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.VA
    reference = "https://www.irs.gov/pub/irs-prior/f4684--2025.pdf#page=1"
    documentation = (
        "Qualifying losses after reimbursements, gains and per-casualty reductions, "
        "as on Form 4684 line 16. Supply this amount to recompute losses even if "
        "they were below the federal AGI floor."
    )
